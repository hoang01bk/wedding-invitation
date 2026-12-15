const edit=document.querySelector('#edit')
const frame=document.querySelector('#card')
const live=document.querySelector('#live')
const closePreview=document.querySelector('#collapse')
const files=new Map()
let delay, generation=0, dirty=false
const step=()=>document.body.dataset.step
function show(page){
 if(!['1','2','3','4','5','guests'].includes(page)) page='2'
 document.body.dataset.step=page
 const id=page==='guests'?page:'step'+page
 document.querySelectorAll('.panel').forEach(el=>el.hidden=el.id!==id)
 document.querySelectorAll('.bar [data-page]').forEach(el=>{
   el.classList.toggle('active',el.dataset.page===page)
   el.classList.toggle('done',Number(el.dataset.page)<Number(page))
 })
 document.querySelector('.steps .active')?.scrollIntoView({block:'nearest',inline:'nearest'})
 history.replaceState(null,'','#'+id)
 window.scrollTo(0,0)
 if(page!=='guests') update();else frame.srcdoc=''
}
for(const btn of document.querySelectorAll('[data-page]')) btn.onclick=()=>show(btn.dataset.page)
// Keep preview scrolling inside the iframe. scrollIntoView also scrolls the editor.
function scrollPreview(target){
 const doc=frame.contentDocument
 const el=doc?.getElementById(target)
 if(!el || !frame.clientWidth)return
 doc.documentElement.style.scrollBehavior='auto'
 frame.contentWindow.scrollTo(0,frame.contentWindow.scrollY+el.getBoundingClientRect().top)
}
function syncFamilies(){
 const rows=frame.contentDocument?.querySelectorAll('[data-family]')
 if(!rows?.length)return false
 for(const row of rows){
   const value=edit.elements[row.dataset.family+'_family'].value.trim()
   row.querySelector('.note').textContent=value
   row.hidden=!value && !row.querySelector('a')
 }
 return true
}
function update(target){
 const version=++generation
 clearTimeout(delay)
 delay=setTimeout(async()=>{
   const data=new FormData(edit)
   for(const input of edit.querySelectorAll('input[type=file]')){
     data.delete(input.name)
     for(const url of files.get(input.name)||[]) data.append('blob_'+input.name,url)
   }
   if(step()==='4'||target==='intro'||document.body.classList.contains('full')) data.set('full','1')
   try{
     const response=await fetch(document.body.dataset.prefix+'/admin/preview',{method:'POST',body:data})
     if(!response.ok) throw Error(response.status===403?'Phiên đã hết hạn. Hãy đăng nhập lại.':'Kiểm tra thông tin đã nhập')
     const html=await response.text()
     if(version!==generation)return
     frame.onload=()=>{
       syncFamilies()
       scrollPreview(document.activeElement?.name?.endsWith('_family')?'event':target)
     }
     frame.srcdoc=html
     live.textContent='Xem trực tiếp'
   }catch(error){if(version===generation) live.textContent=error.message}
 },200)
}
function change(input){
 const key=input.name
 if(key==='preview_side'){update('event');return}
 dirty=true
 if(key.endsWith('_family') && syncFamilies()){
   scrollPreview('event')
   return
 }
 if(input.type==='file'){
   for(const url of files.get(key)||[]) URL.revokeObjectURL(url)
   files.set(key,Array.from(input.files,f=>URL.createObjectURL(f)))
   if((key==='cover'||key.endsWith('_pic'))&&input.files.length) input.parentElement.querySelector('img').src=files.get(key)[0]
 }
 let target='top'
 if(/family|phone|note|address|venue|maps|split|2$/.test(key)) target='event'
 if(key.endsWith('_pic')) target=key.replace('clear_','')
 if(/^(ritual|wedding)_/.test(key))target='rite-'+key.split('_')[0]
 if(key==='love_story')target='story'
 if(key.includes('qr')) target='gifts'
 if(['photos','remove'].includes(key)) target='album'
 if(['memory','milestone'].includes(key)) target='story'
 if(key==='envelope')target='intro'
 update(target)
}
edit.oninput=e=>change(e.target)
edit.addEventListener('click',e=>{
 if(e.target.closest('#timeline button,#add')) setTimeout(()=>change({name:'memory'}))
},true)
edit.addEventListener('invalid',e=>{
 const panel=e.target.closest('.panel')
 if(panel.hidden&&!edit.querySelector(':invalid')?.closest('.panel:not([hidden])')) show(panel.id.slice(4))
},true)
edit.onsubmit=e=>{
 if(!e.submitter) e.preventDefault()
 else dirty=false
}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}}
function expand(active){
 if(!active)document.body.classList.remove('mobile-test')
 document.body.classList.toggle('full',active)
 closePreview.hidden=!active
 if(!active)update()
}
for(const id of ['expand','enlarge'])document.getElementById(id).onclick=()=>{
 expand(true)
 if(step()!=='4')update('intro')
}
closePreview.onclick=()=>expand(false)
window.onkeydown=e=>{if(e.key==='Escape')expand(false)}
setTimeout(()=>document.querySelectorAll('.notice').forEach(el=>el.remove()),4500)
function openCeremony(){
 if(location.hash!=='#ceremony-info')return
 show('2')
 history.replaceState(null,'','#ceremony-info')
 requestAnimationFrame(()=>document.querySelector('#ceremony-info').scrollIntoView())
 update('rites')
}
if(location.hash==='#ceremony-info')openCeremony()
else show(location.hash.slice(1).replace('step',''))
window.addEventListener('hashchange',openCeremony)
document.querySelector('#back').onclick=()=>show(step()==='guests'?'2':step()==='1'?'guests':String(Number(step())-1))
document.querySelector('#quick').onclick=()=>{update('intro');expand(true)}
document.querySelector('#try').onclick=()=>{document.body.classList.add('mobile-test');update('top');expand(true)}
edit.addEventListener('input',({target})=>{
 if(['bride','groom','cover'].includes(target.name)){
   for(const sample of edit.querySelectorAll('.choice span,.choice .letter')){
     sample.querySelector('u:first-of-type').textContent=edit.elements.groom.value
     sample.querySelector('u:last-of-type').textContent=edit.elements.bride.value
     if(target.name==='cover'&&target.files.length)sample.style.setProperty('--pic','url('+files.get('cover')[0]+')')
   }
 }
})

function syncWine(){
 const wine=['wine','vuquy'].includes(edit.elements.theme.value)
 document.querySelector('#ritual').hidden=edit.elements.theme.value!=='vuquy'
 document.querySelector('#wine-pics').hidden=!wine
}
edit.addEventListener('change',syncWine)
syncWine()

for(const group of edit.querySelectorAll('.ceremony')){
 const fields=Array.from(group.querySelectorAll('input'))
 function validateSchedule(){
   const enabled=fields.some(input=>input.value.trim())
   fields[0].required=fields[1].required=enabled
 }
 group.addEventListener('input',validateSchedule)
 validateSchedule()
}
