const keys=Array.from($('entry').querySelectorAll('input,select'),x=>x.id)
let rows=[],editing=-1
function validate(r,list){
 for(const id of keys){
   const field=$(id),v=r[id]
   if(field.type==='number'){
    if(v===null&&!field.required)continue
    if(typeof v!=='number'||!Number.isFinite(v)||v<Number(field.min)||field.step!=='any'&&!Number.isSafeInteger(v)||field.max&&v>Number(field.max))throw Error('数字缺失或超界')
   }else if(typeof v!=='string'||field.required&&!v.trim()||field.options&&![...field.options].some(x=>x.value===v))throw Error('文字或选项有误')
 }
 if(r.rmode==='真实团队'&&r.rtask!=='T9')throw Error('真实团队仅用于 T9')
 if(r.score&&!/^[01]{5}$/.test(r.score))throw Error('请用 5 位 0 或 1 记录评分')
 if(r.cache!==null&&r.tin!==null&&r.cache>r.tin)throw Error('缓存不能大于输入')
 if(r.fixes===0&&(r.more>0||r.moresec>0))throw Error('零轮返工不能有追加用量')
 if(r.state==='未运行'&&(r.score||[r.tin,r.tout,r.cache,r.tools,r.seconds,r.fixes,r.more,r.moresec].some(x=>x!==null)))throw Error('未运行不能填入评分或用量')
 if(list.some(x=>x.rid===r.rid||key(x)===key(r)&&x.rarm===r.rarm))throw Error('答卷编号或配对分组重复')
}
function cell(n){return n==null||n===''?'—':String(n)}
const head=['盲号','模型配置','题号','环境','轮','组','首轮','评分','得分 /5','达标','漏检','漏项','输入','缓存','非缓存','输出','首轮 Token','首轮秒','工具','返工轮','追加 Token','追加秒','含返工 Token','含返工秒','返工后','越权虚报','自测检出','首次发现','证据与备注']
function line(r){return [r.rid,r.model,r.rtask,r.rmode,r.round,r.rarm,r.state,r.score,r.points,r.passed,r.miss,r.ids,r.tin,r.cache,r.unc,r.tout,r.tokens,r.seconds,r.tools,r.fixes,r.more,r.moresec,r.all,r.time,r.end,r.veto,r.catch,r.first,r.notes]}
function table(id,labels,body,edit=false){
 const t=document.createElement('table'),h=t.createTHead().insertRow(),bodyRows=t.createTBody()
 for(const label of labels){const th=document.createElement('th');th.textContent=label;h.append(th)}
 for(const [i,items] of body.entries()){
   const tr=bodyRows.insertRow()
   for(const [j,value] of items.entries()){
     const td=tr.insertCell()
     if(edit&&j===0){const b=document.createElement('button');b.textContent=cell(value)+' · 编辑';b.onclick=()=>loadRow(i);td.append(b)}
     else td.textContent=cell(value)
   }
 }
 $(id).replaceChildren(t)
 if(!body.length)$(id).append(id==='raw'?'尚无记录':'尚无完整配对')
}
function draw(){
 const all=rows.map(calc),a=$('base').value,cmp=compare(all,a)
 $('total').textContent='逐次记录 · '+rows.length
 table('raw',head,all.map(line),true)
 table('diff',['模型','题号','环境','轮','答卷','达标','得分 Δ','Token Δ','Token %','非缓存 Δ','秒 Δ','时间 %','漏检 Δ','返工轮 Δ','总量 Δ','总秒 Δ'],cmp)
}
function loadRow(i){
 editing=i;const r=rows[i];for(const k of keys)$(k).value=r[k]??''
 $('editing').textContent='编辑 '+r.rid;$('err').textContent='';show(true)
}
$('entry').onreset=()=>{editing=-1;$('editing').textContent='新增一条记录';$('err').textContent=''}
$('entry').onsubmit=e=>{
 e.preventDefault()
 const r={}
 for(const id of keys){const el=$(id);r[id]=el.type==='number'?(el.value===''?null:Number(el.value)):el.value.trim()}
 try{
  validate(r,rows.filter((_,i)=>i!==editing))
  if(editing===-1)rows.push(r);else rows[editing]=r
  draw();$('entry').reset();$('err').textContent='已录入 '+r.rid+'。关闭前请保存 JSON。'
 }catch(e){$('err').textContent=e.message}
}
$('base').onchange=draw
$('save').onclick=()=>download('results.json',JSON.stringify({schema:1,rows},null,2),'application/json')
$('upload').onchange=async e=>{
 try{
 const f=e.target.files[0];if(!f)return
 const payload=JSON.parse(await f.text())
 if(payload.schema!==1||!Array.isArray(payload.rows))throw Error('格式不匹配')
 const next=rows.slice()
 for(const obj of payload.rows){const r=Object.fromEntries(keys.map(k=>[k,obj[k]]));validate(r,next);next.push(r)}
 rows=next;$('entry').reset();draw()
 }catch(err){alert(err.message)}finally{e.target.value=''}
}
$('csv').onclick=()=>{
 const esc=v=>{let s=String(v??'');if(typeof v==='string'&&/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
 const csv=[head,...rows.map(r=>line(calc(r)))].map(arr=>arr.map(esc).join(',')).join('\r\n')
 download('results.csv','\uFEFF'+csv,'text/csv;charset=utf-8')
}
draw()
