<?php
declare(strict_types=1);
/** Runs production callbacks with in-memory WP doubles. Never boots WP or contacts a site. */
define('ABSPATH', __DIR__ . '/unused/');
class WP_Error {
    public function __construct(public string $code, public string $message, public array $data) {}
}
class WP_REST_Request {
    public function __construct(private array $params, private string $nonce='fixture-nonce') {}
    public function get_param($key) { return $this->params[$key] ?? null; }
    public function has_param($key) { return array_key_exists($key, $this->params); }
    public function get_header($key) { return strtolower($key)==='x-wp-nonce' ? $this->nonce : ''; }
}
class Fixture_Response {
    public array $headers = [];
    public function __construct(public array $data) {}
    public function header($key,$value) { $this->headers[$key] = $value; }
}
function rest_ensure_response($data) { return new Fixture_Response($data); }
function is_wp_error($value) { return $value instanceof WP_Error; }
function add_action(...$unused) {}
function apply_filters($name,$value,...$unused) { return $value; }
function absint($n) { return abs((int)$n); }
function wp_json_encode($v,$flags=0) { return json_encode($v,$flags|JSON_THROW_ON_ERROR); }
function sanitize_text_field($v) { return trim(strip_tags($v)); }
function sanitize_textarea_field($v) { return sanitize_text_field($v); }
function esc_url_raw($value,...$unused) { return $value; }
function esc_url($value,...$unused) { return $value; }
function esc_attr($value) { return htmlspecialchars($value, ENT_QUOTES, 'UTF-8'); }
function is_email($value) { return filter_var($value,FILTER_VALIDATE_EMAIL); }
function is_user_logged_in() { return true; }
function get_current_user_id() { return 61; }
function wp_verify_nonce($value,$action) { return $value==='fixture-nonce' && $action==='wp_rest'; }
function get_transient($key) { return $key==='esc_vb_'.hash('sha256','fixture-ticket') ? ['user_id'=>61] : false; }
function current_user_can($cap,$id=0) { return ($cap==='upload_files' || $cap==='edit_theme_options' || $cap==='edit_post') && $id!==902; }
function user_can($user,$cap,$id=0) { return current_user_can($cap,$id); }
function wp_get_attachment_image_src($id,$size) { return $id===401?[!empty($GLOBALS['relative_info_media'])?'/wp-content/uploads/new.jpg':'https://admin.builder.example.test/wp-content/uploads/new.jpg',100,100]:false; }
function get_post($id) { return isset($GLOBALS['posts'][$id]) ? clone $GLOBALS['posts'][$id] : null; }
function get_post_field($key,$id) { return get_post($id)->$key ?? ''; }
function get_post_meta($id,$key,$single) { return $GLOBALS['meta'][$id][$key] ?? ''; }
function metadata_exists($kind,$id,$key) { return isset($GLOBALS['meta'][$id][$key]); }
function update_post_meta($id,$key,$value) { $GLOBALS['meta'][$id][$key]=$value; }
function delete_post_meta($id,$key) { unset($GLOBALS['meta'][$id][$key]); }
function get_posts($args) {
    return array_values(array_map(
        static fn($p)=>clone $p,
        array_filter($GLOBALS['posts'],static fn($p)=>$p->post_type===$args['post_type'] && $p->post_status===$args['post_status'])
    ));
}
function get_field($key,$id,...$unused) { return get_post_meta($id,$key,true); }
function update_field($key,$value,$id) { update_post_meta($id,$key,$value); }
function wp_update_post($args,...$unused) {
    $post=$GLOBALS['posts'][$args['ID']];
    foreach ($args as $key=>$value) { $post->$key=$value; }
    return $post->ID;
}
function esc_pse_page_lang($id) { return [41=>'vi',42=>'en'][$id] ?? ''; }
function esc_pse_find_menu_object($group,$lang) { return (object)['term_id'=>$lang==='vi'?51:52,'name'=>'Header '.$lang]; }
function esc_pse_get_menu_meta($id) { return ['type'=>'dropdown','lang'=>$id===51?'vi':'en']; }
function esc_pse_get_menu_item_link_mode($item) { return $item->type; }
function wp_get_nav_menu_items($id,$args) {
    $ids=$id===51?[71,72,73]:[81];
    $items=array_map('get_post',$ids);
    usort($items,static fn($a,$b)=>$a->menu_order <=> $b->menu_order);
    return $items;
}
function get_post_type($id) { return get_post($id)->post_type ?? null; }
function wp_attachment_is_image($id) { return $id===401; }
function wp_get_attachment_url($id) { return $id===401 ? 'https://admin.builder.example.test/wp-content/uploads/new.jpg' : false; }
function wp_parse_url($url,$component=-1) { return parse_url($url,$component); }
function wp_get_attachment_metadata($id) { return []; }
function home_url($path='') { return 'https://admin.builder.example.test'.$path; }
function site_url($path='') { return home_url($path); }
function esc_vb_page_rules($id) { return $id===41?['fixture_gallery'=>esc_vb_table_rule('fixture_gallery')]:[]; }
function esc_vb_table_rules() { return esc_vb_page_rules(41); }
function esc_vb_authorize_change_request($request) {
    return $request->get_param('ticket')==='fixture-ticket' &&
        in_array($request->get_param('page_id'),[41,42],true)
        ? true : new WP_Error('fixture_scope_denied','Ticket mismatch',['status'=>403]);
}
function esc_vb_text_authorize($request) {
    $auth=esc_vb_authorize_change_request($request);
    if (is_wp_error($auth)) return $auth;
    return wp_verify_nonce($request->get_header('x-wp-nonce'),'wp_rest') &&
        $request->get_param('page_id')===41 &&
        in_array($request->get_param('table_id'),['fixture_gallery','fixture_products'],true)
        ? true : new WP_Error('fixture_scope_denied','Table mismatch',['status'=>403]);
}
function esc_vb_table_rule($id) { return $id==='fixture_gallery'?['text'=>['title'],'images'=>['image']]:[]; }
function esc_vb_table_editor_mode($id) { return 'repeater'; }
function esc_vb_get_table_mapping() { return ['fixture_gallery'=>201,'fixture_products'=>202]; }
function esc_vb_record_change($value) { $GLOBALS['journal'][]=$value; }
function get_option($id,$default=[]) {
    return $id==='tablepress_meta_fixture_products'?['api'=>'Product']:$default;
}
function esc_vb_text_load_table($id) {
    if (!isset($GLOBALS['tables'][$id])) return new WP_Error('fixture_table_missing','Fixture table missing',['status'=>404]);
    $model = new class {
        function save($table) { $GLOBALS['tables'][$table['id']]=$table; return $table['id']; }
    };
    return [$model,$GLOBALS['tables'][$id]];
}
function esc_vb_text_current_version($page,$id) { return hash('sha256', serialize([$page,$GLOBALS['tables'][$id]])); }
function esc_vb_cell_is_image($raw) { return is_string($raw) && str_contains($raw,'<img'); }
function confirm($condition,string $label) {
    if (!$condition) throw new RuntimeException('Fixture check failed: '.$label);
}
function data($response) {
    if (is_wp_error($response)) throw new RuntimeException($response->code.': '.$response->message);
    return $response->data;
}
function denied($response,$code) { confirm(is_wp_error($response) && $response->code===$code, $code); }
function request(array $data,string $nonce='fixture-nonce') {
    return new WP_REST_Request($data+['page_id'=>41,'ticket'=>'fixture-ticket'],$nonce);
}

$phpSource = getenv('PHP_SOURCE') ?: 'source-php';
$dir = $phpSource . '/wp-content/plugins/esc-visual-builder/includes/';
foreach (['shared-menu.php','shared-footer.php','shared-footer-media.php','image-editor.php','item-manager.php'] as $file) require $dir.$file;
$posts = [];
foreach ([71=>['Alpha',0,1],72=>['Beta',0,2],73=>['Child of Alpha',71,3],81=>['English only',0,1]] as $id=>$row) {
    $posts[$id]=(object)['ID'=>$id,'post_type'=>'nav_menu_item','post_status'=>'publish','post_title'=>$row[0],
        'title'=>$row[0],'type'=>'custom','url'=>'/item-'.$id,'target'=>'','menu_item_parent'=>$row[1],
        'menu_order'=>$row[2],'post_modified_gmt'=>'2026-01-01 00:00:00'];
}
foreach ([901,902] as $id) $posts[$id]=(object)['ID'=>$id,'post_type'=>'thong-tin-chung','post_status'=>'publish'];
$posts[401]=(object)['post_type'=>'attachment'];
$meta = [71=>['_esc_menu_description'=>'Unchanged description'],901=>['product_lang'=>'vi','tencongty'=>'Before footer'],
         902=>['product_lang'=>'en','tencongty'=>'English unchanged']];
$tables = [
    'fixture_gallery'=>['id'=>'fixture_gallery','options'=>['width'=>200],'visibility'=>['rows'=>[1,1,1,1]],'data'=>[
        ['title','image','opaque'],['Label','Image','Complex'],
        ['Card A','<img src="/wp-content/uploads/old.jpg" alt="Before alt" width="200">','<strong>Do not change</strong>'],
        ['Card B','<img src="/wp-content/uploads/other.jpg" alt="Other alt" width="200">','Legacy'],
    ]],
    'fixture_products'=>['id'=>'fixture_products','data'=>[['key','title'],['ID','Title'],['123','Upstream']]],
];
$journal = [];

$header = data(esc_vb_menu_read(request(['item_id'=>71])));
confirm($header['lang']==='vi' && $header['order_position']===1,'Header stays bound to source locale');
denied(esc_vb_menu_read(request(['item_id'=>81])), 'menu_item_outside_preview');
$headerEdit=['item_id'=>71,'expected_version'=>$header['version'],'label'=>'After header'];
denied(esc_vb_menu_save(request($headerEdit,'wrong-nonce')), 'menu_editor_denied');
data(esc_vb_menu_save(request($headerEdit)));
$headerRead=data(esc_vb_menu_read(request(['item_id'=>71])));
confirm($headerRead['label']==='After header' && $headerRead['description']==='Unchanged description','Header independent readback and untouched fields');
denied(esc_vb_menu_save(request($headerEdit)), 'menu_version_conflict');
data(esc_vb_menu_move(request(['item_id'=>71,'direction'=>'down','expected_version'=>$headerRead['version']])));
$headerOrder=data(esc_vb_menu_read(request(['item_id'=>71])));
confirm($headerOrder['order_position']===2 && get_post(73)->menu_order===3,'Native header sibling reorder leaves child unchanged');

$footer = data(esc_vb_footer_read(request(['field'=>'tencongty'])));
confirm($footer['info_id']===901 && $footer['lang']==='vi','Footer resolves actual locale Info record');
denied(esc_vb_footer_read(request(['field'=>'tencongty','page_id'=>42])),'footer_info_denied');
$footerEdit=['field'=>'tencongty','expected_version'=>$footer['version'],'value'=>'After footer'];
data(esc_vb_footer_save(request($footerEdit)));
$footerRead=data(esc_vb_footer_read(request(['field'=>'tencongty'])));
confirm($footerRead['value']==='After footer' && get_post_meta(902,'tencongty',true)==='English unchanged','Footer independent readback and untouched locale');
denied(esc_vb_footer_save(request($footerEdit)),'footer_version_conflict');
$social=data(esc_vb_footer_read(request(['field'=>'facebook'])));
denied(esc_vb_footer_save(request(['field'=>'facebook','expected_version'=>$social['version'],'value'=>'javascript:alert(1)'])),'footer_url_invalid');
data(esc_vb_footer_save(request(['field'=>'facebook','expected_version'=>$social['version'],'value'=>'https://facebook.com/fixture'])));
confirm(get_post_meta(901,'facebook',true)==='https://facebook.com/fixture','Social canonical ACF');
denied(esc_vb_footer_bct_read(request(['field'=>'unapproved'])),'footer_invalid_field');
$logo=data(esc_vb_footer_bct_read(request(['field'=>'logo'])));
data(esc_vb_footer_bct_save(request(['field'=>'logo','expected_version'=>$logo['version'],'media_id'=>401])));
confirm(get_post_meta(901,'logo',true)===401 && get_post_meta(901,'bocongthuong',true)==='', 'Logo isolated from BCT');
denied(esc_vb_footer_bct_save(request(['field'=>'logo','expected_version'=>$logo['version'],'media_id'=>401])),'footer_media_version_conflict');
denied(esc_vb_footer_bct_read(request(['field'=>'logo','page_id'=>42])),'footer_info_denied');
$snapshot=esc_vb_info_preview_snapshot(41,(object)['ID'=>61]);
confirm($snapshot['lang']==='vi' && $snapshot['values']['logo']['src']===wp_get_attachment_url(401) && $snapshot['values']['facebook']==='https://facebook.com/fixture','Fresh private Info snapshot');
confirm(esc_vb_info_preview_snapshot(42,(object)['ID'=>61])===null,'No cross-language unauthorized snapshot');
$GLOBALS['relative_info_media']=true;
$relativeLogo=data(esc_vb_footer_bct_read(request(['field'=>'logo'])));
confirm($relativeLogo['src']==='https://admin.builder.example.test/wp-content/uploads/new.jpg','Relative WordPress image URL must use WordPress origin, not Astro iframe origin');
$relativeSnapshot=esc_vb_info_preview_snapshot(41,(object)['ID'=>61]);
confirm($relativeSnapshot['values']['logo']['src']===$relativeLogo['src'],'Relative media snapshot must publish normalized URL');
$relativeNoop=data(esc_vb_footer_bct_save(request(['field'=>'logo','expected_version'=>$relativeLogo['version'],'media_id'=>401])));
confirm($relativeNoop['src']===$relativeLogo['src'],'Media save result uses absolute WordPress URL for AJAX preview');
unset($GLOBALS['relative_info_media']);

$table=['table_id'=>'fixture_gallery'];
$image=$table+['row'=>0,'field'=>'image'];
$imageStart=data(esc_vb_image_read(request($image)));
$imageRead=$imageStart['images'][0]+['version'=>$imageStart['version'],'alt'=>$imageStart['images'][0]['seo']['html_alt']];
$imageEdit=$image+['expected_version'=>$imageRead['version'],'original_hash'=>$imageRead['hash'],
    'attachment_id'=>401,'alt'=>'After alt'];
data(esc_vb_image_save(request($imageEdit)));
$imageReload=data(esc_vb_image_read(request($image)));
$imageAfter=$imageReload['images'][0]+['version'=>$imageReload['version'],'alt'=>$imageReload['images'][0]['seo']['html_alt']];
confirm(str_ends_with($imageAfter['url'],'/new.jpg') && $imageAfter['alt']==='After alt' &&
    str_contains($tables['fixture_gallery']['data'][2][1],'width="200"'),'Image and alt readback preserve layout values');
denied(esc_vb_image_save(request($imageEdit)),'builder_gallery_conflict');

$item=data(esc_vb_item_read(request($table)));
$edit=$table+['row'=>0,'expected_version'=>$item['version'],'expected_row_hash'=>$item['row_hashes'][0]];
denied(esc_vb_item_update(request($edit+['values'=>['opaque'=>'Cannot write this']])), 'item_locked_field');
denied(esc_vb_item_update(request(['table_id'=>'fixture_products','row'=>0,'values'=>['title'=>'Do not write']])), 'item_product_readonly');
data(esc_vb_item_update(request($edit+['values'=>['title'=>'Card A saved']])));
$updated=data(esc_vb_item_read(request($table)));
confirm($updated['items'][0]['title']==='Card A saved' && $updated['items'][0]['image']['alt']==='After alt' &&
    $updated['items'][0]['opaque']==='<strong>Do not change</strong>', 'Partial update preserves other cells');
$swap=$table+['expected_version'=>$updated['version'],'from_row'=>0,'to_row'=>1];
denied(esc_vb_item_swap(request($swap+['expected_row_hashes'=>array_reverse($updated['row_hashes'])])),'item_swap_identity');
$headers=array_slice($tables['fixture_gallery']['data'],0,2);
data(esc_vb_item_swap(request($swap+['expected_row_hashes'=>$updated['row_hashes']])));
$ordered=data(esc_vb_item_read(request($table)));
confirm(array_column($ordered['items'],'title')===['Card B','Card A saved'] &&
    array_slice($tables['fixture_gallery']['data'],0,2)===$headers &&
    $tables['fixture_gallery']['options']===['width'=>200] && count($journal)===3,
    'Item reorder preserves reserved rows/options and journals only committed writes');

echo wp_json_encode([
    'status'=>'PASS','scope'=>'synthetic-production-callbacks','sourceSha'=>getenv('PHP_SOURCE_SHA') ?: null,
    'header'=>['before'=>$header,'after'=>$headerRead,'ordered'=>$headerOrder],
    'footer'=>['before'=>$footer,'after'=>$footerRead],
    'image'=>['before'=>$imageRead,'after'=>$imageAfter],
    'items'=>['before'=>$updated['items'],'ordered'=>$ordered['items']],
],JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES),"\n";
