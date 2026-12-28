class Option {}
const fs=require('fs'),assert=require('assert');
const window={},devicePixelRatio=1;
const noop=()=>{},ctx=new Proxy({},{get:()=>noop}),els={};
const document={getElementById:id=>els[id]??={style:{},value:'10',clientWidth:800,clientHeight:220,getContext:()=>ctx,add:noop,replaceChildren:noop}};
const getComputedStyle=()=>({color:'green'});
eval(fs.readFileSync('scope.html','utf8').split('<script>')[1].split('</script>')[0].replace(/tick\(\)\s*$/,'')+`
const s={active:false,ports:[],points:[],status:'Нет связи'};
update(s);assert($('link').disabled);
update({...s,active:true,live:true,points:[[0,200,34,null],[.05,230,30,null]]});
assert.equal($('v2').textContent,'Нет данных');assert.equal($('v1').textContent,'30,0 см');
update({...s,active:true,live:true,points:[[0,200,34,null],[.05,230,null,0]]});
assert.equal($('v2').textContent,'0,0 °/с');assert.equal($('v1').textContent,'Нет данных');
$('hold').onclick();$('hold').onclick();offline();
`);
