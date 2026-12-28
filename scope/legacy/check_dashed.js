class Option {}
const fs=require('fs'),assert=require('assert');
const window={},devicePixelRatio=1;
let count=0;const noop=()=>{},ctx=new Proxy({},{get:(t,k)=>k==="setLineDash"?()=>count++:noop}),els={};
const document={getElementById:id=>els[id]??={style:{},value:'10',clientWidth:800,clientHeight:220,getContext:()=>ctx,add:noop,replaceChildren:noop}};
const getComputedStyle=()=>({color:'green'});
eval(fs.readFileSync('scope.html','utf8').split('<script>')[1].split('</script>')[0].replace(/tick\(\)\s*$/,'')+`
for(const [dt,broken,want] of [[.768,false,1],[.05,false,0],[1.6,false,0],[.768,true,0]]){
 count=0;plot('a',[[0,200,22,null],[dt,230,21,null,broken]],2,'см',true);assert.equal(count,want);
}
count=0;plot('a',[[0,200,22,null],[.4,230,null,null],[.768,230,21,null]],2,'см',true);assert.equal(count,0);
const s={active:false,ports:[],points:[],status:'Нет связи'};
update(s);assert($('link').disabled);
update({...s,active:true,live:true,points:[[0,200,34,null],[.05,230,30,null]]});
assert.equal($('v2').textContent,'Нет данных');assert.equal($('v1').textContent,'30,0 см');
update({...s,active:true,live:true,points:[[0,200,34,null],[.05,230,null,0]]});
assert.equal($('v2').textContent,'0,0 °/с');assert.equal($('v1').textContent,'Нет данных');
$('hold').onclick();$('hold').onclick();offline();
`);
