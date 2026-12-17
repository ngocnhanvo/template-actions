/** Synthetic Chromium contract for actual Chatbox modules; never contacts WP or a storefront. */
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { createRequire, stripTypeScriptTypes } from 'node:module';
import path from 'node:path';

const require = createRequire(path.resolve('.qa/package.json'));
const { chromium } = require(process.env.QA_PLAYWRIGHT_PACKAGE || 'playwright');
const source = path.resolve(process.env.ASTRO_SOURCE || 'source-astro');
const output = path.resolve(process.env.QA_ARTIFACTS || 'artifacts/chatbox');
const sha = execFileSync('git', ['-C', source, 'rev-parse', 'HEAD'], {encoding:'utf8'}).trim();
const modules = new Map();
for (const name of ['chatStream', 'agentChatContent', 'chatEnhancements']) {
  const sourceText = await readFile(path.resolve(source, 'src/lib/agent', name + '.ts'), 'utf8');
  modules.set('/' + name + '.js', stripTypeScriptTypes(sourceText,{mode:'transform'}));
}
const markup = '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>' +
  'body{margin:20px;font:16px sans-serif}' +
  '#scroller{height:160px;width:300px;overflow-y:auto;overflow-anchor:none;border:1px solid}' +
  '#messages p{height:38px;margin:0}' +
  '</style><title>Template offline Chatbox fixture</title>' +
  '<div id="scroller"><div id="messages"></div></div><p id="status"></p><p id="partial"></p><p id="final"></p>' +
  '<script type="module">import * as reader from "/chatStream.js"; import * as ui from "/agentChatContent.js";' +
  'window.reader=reader;window.ui=ui;const list=document.querySelector("#messages");' +
  'for(let i=1;i<=32;i++)list.insertAdjacentHTML("beforeend","<p>Tin "+i+"</p>");</script></html>';

let active;
let finishAnswer;
let original = 0;
let legacy = 0;
const evidence = {};
const event = (res, type, data) => res.write('event: ' + type + '\ndata: ' + JSON.stringify(data) + '\n\n');
const server = createServer(async (req, res) => {
  if (modules.has(req.url)) {
    res.writeHead(200, {'Content-Type':'text/javascript; charset=utf-8'}); res.end(modules.get(req.url)); return;
  }
  if (req.url === '/') {
    res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'}); res.end(markup); return;
  }
  if (req.url === '/api/agent/chat') {
    legacy++; res.writeHead(500); res.end(); return;
  }
  if (req.url !== '/api/agent/chat-stream' || req.method !== 'POST') {
    res.writeHead(404); res.end(); return;
  }
  original++;
  res.on('close', () => { if (active === res) active = undefined; });
  let raw = '';
  for await (const b of req) raw += b.toString();
  const body = JSON.parse(raw);
  if (!/^[\da-f-]{36}$/i.test(body.turnId)) {
    res.writeHead(400); res.end(); return;
  }
  res.writeHead(200, {'Content-Type':'text/event-stream; charset=utf-8','Cache-Control':'no-store'});
  event(res,'status',{code:'retrieving',message:'Đang tra cứu…'});
  event(res,'delta',{text:'Kết quả tạm'});
  if (body.message === 'Mất kết nối') {
    res.end(); // No terminal frame: incomplete must not be accepted.
    return;
  }
  active = res;
  finishAnswer = () => {
    event(res,'delta',{text:' không dùng làm kết quả cuối'});
    event(res,'done',{reply:'Kết quả cuối: bể 90 lít.',suggestions:[],
      actions:[{type:'link',label:'Xem bể',url:'/san-pham/be-90'}]});
    res.end();
  };
});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
try {
  browser = await chromium.launch({headless:true,args:['--no-sandbox'],
    ...(process.env.CHROMIUM_PATH ? {executablePath:process.env.CHROMIUM_PATH} : {})});
  const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  const outside = [];
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin === origin) return route.continue();
    outside.push(route.request().url()); return route.abort();
  });
  await page.goto(origin);
  await page.waitForFunction(() => !!window.reader && !!window.ui);
  await page.evaluate(() => {
    window.runTurn = message => new Promise(resolve => {
      const id = window.reader.createChatTurnId();
      const start = performance.now();
      const timing = {status:null, firstDelta:null, complete:null};
      window.reader.readChatStream(message,id,
        status => { timing.status ??= performance.now() - start; document.querySelector('#status').textContent = status.message; },
        delta => { timing.firstDelta ??= performance.now() - start; document.querySelector('#partial').textContent = delta; })
        .then(data => { timing.complete = performance.now() - start;
          document.querySelector('#final').textContent = data.reply; resolve({ok:true,data,timing}); })
        .catch(() => resolve({ok:false,timing}));
    });
    window.turn = window.runTurn('So sánh bể');
  });
  await page.waitForFunction(() => document.querySelector('#partial').textContent === 'Kết quả tạm');
  assert.equal(await page.locator('#final').textContent(),'');
  assert.equal(await page.locator('#status').textContent(),'Đang tra cứu…');
  assert.equal(typeof finishAnswer,'function','client received delta while server held completion');
  finishAnswer();
  const result = await page.evaluate(() => window.turn);
  assert.equal(result.ok,true);
  assert.equal(result.data.reply,'Kết quả cuối: bể 90 lít.');
  assert.equal(result.data.actions[0].url,'/san-pham/be-90');
  assert.ok(result.timing.firstDelta <= result.timing.complete);
  evidence.stream = {receivedBeforeServerCompletion:true, ...result.timing};

  const failed = await page.evaluate(() => window.runTurn('Mất kết nối'));
  assert.equal(failed.ok,false,'a body without done must fail');
  assert.equal(original,2,'one POST per turn');
  assert.equal(legacy,0,'interrupted turn never replays');
  evidence.interruption = 'PASS';

  const ui = await page.evaluate(() => {
    const scroller = document.querySelector('#scroller');
    scroller.scrollTop = 240;
    const before = scroller.scrollTop;
    window.ui.keepChatPosition(scroller, () => {
      document.querySelector('#messages').insertAdjacentHTML('beforeend','<p>Đoạn mới</p>');
    });
    const html = window.ui.sanitizeAgentMarkdown('<p><strong>Giá</strong></p><form><button>Không</button></form>',document);
    const host = document.createElement('div'); host.append(html);
    const actions = window.ui.safeAgentActions([
      {type:'link',label:'Xem bể',url:'/san-pham/be-90'},
      {type:'link',label:'Ngoài site',url:'https://outside.example/'},
      {type:'purchase',label:'Mua tự động',url:'/checkout'},
    ],location.origin);
    return {before,after:scroller.scrollTop,formatted:!!host.querySelector('strong'),
      droppedForm:!host.querySelector('form'),actions};
  });
  assert.equal(ui.after,ui.before,'reader position preserved');
  assert.equal(ui.formatted,true);
  assert.equal(ui.droppedForm,true);
  assert.equal(ui.actions.length,1,'only grounded local navigation remains');
  assert.equal(ui.actions[0].label,'Xem bể');
  assert.deepEqual(outside,[]);
  await page.evaluate(async () => {
    const {installChatEnhancements} = await import('/chatEnhancements.js');
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      writeText: async text => { window.clipboardFixture = text; }
    }});
    const panel = document.createElement('section');
    panel.id = 'qa-chat';
    panel.style.cssText = 'position:fixed;bottom:16px;right:16px;width:280px;height:350px;background:white;z-index:99';
    panel.innerHTML = '<header id="chat-header"><div class="pointer-events-auto"></div></header>' +
      '<div id="qa-messages"><div class="self-end">Hỏi giá</div><div><p>Giá 150.000 đ</p>' +
      '<span data-chat-copy-exclude>Trang trí</span></div>' +
      '<div data-chat-streaming>Không copy đoạn đang viết</div></div>';
    document.body.append(panel);
    installChatEnhancements(panel,panel.querySelector('#qa-messages'));
  });
  await page.getByRole('button',{name:'Sao chép câu trả lời',exact:true}).click();
  assert.equal(await page.evaluate(() => window.clipboardFixture),'Giá 150.000 đ');
  await page.getByRole('button',{name:'Sao chép toàn bộ hội thoại',exact:true}).click();
  assert.equal(await page.evaluate(() => window.clipboardFixture),'Bạn: Hỏi giá\n\nTrợ lý: Giá 150.000 đ');
  const grip = page.getByRole('button',{name:'Kéo chéo hoặc dùng phím mũi tên để đổi kích thước'});
  await grip.focus();
  let previousWidth = await page.locator('#qa-chat').evaluate(el => el.getBoundingClientRect().width);
  await page.keyboard.press('ArrowLeft');
  assert.ok(await page.locator('#qa-chat').evaluate(el => el.getBoundingClientRect().width) > previousWidth);
  await page.setViewportSize({width:320,height:360});
  await page.waitForFunction(() => {
    const r = document.querySelector('#qa-chat').getBoundingClientRect();
    return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight;
  });
  evidence.ui = 'PASS';
  evidence.clipboardAndViewport = 'PASS';
  console.log('SYNTHETIC_CHATBOX=PASS sha=' + sha + ' requests=' + original);
} finally {
  active?.destroy();
  await browser?.close();
  server.closeAllConnections();
  server.close();
  await mkdir(output,{recursive:true});
  await writeFile(path.join(output,'contract.json'),JSON.stringify({sha,synthetic:true,evidence},null,2));
}
