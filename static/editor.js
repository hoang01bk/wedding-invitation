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
 if(key.startsWith('agenda_')||key==='schedule_main'||key==='schedule_heading')target='rite-'+(input.closest?.('.agenda-entry')?.dataset.id||'')
 if(key==='love_story')target='story'
 if(key.includes('qr')) target='gifts'
 if(['photos','remove','album_layout'].includes(key)) target='album'
 if(['memory','milestone'].includes(key)) target='story'
 if(key==='envelope'||key.startsWith('fx_'))target='intro'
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
let uploading=false, uploadsReady=false
const uploadedFiles=new WeakMap()
edit.onsubmit=async e=>{
 if(!e.submitter){e.preventDefault();return}
 if(document.body.dataset.remoteMedia!=='1'||uploadsReady){dirty=false;return}
 e.preventDefault()
 if(uploading)return
 uploading=true
 const submitter=e.submitter
 const buttons=[...document.querySelectorAll('button[form="edit"]')]
 const fileInputs=[...edit.querySelectorAll('input[type=file]')]
 const controls=[...edit.elements]
 const previousDisabled=controls.map(input=>input.disabled)
 // Freeze the edit while signing/uploading; the CSRF token is captured first.
 const csrf=edit.elements.token.value
 controls.forEach(input=>input.disabled=true)
 buttons.forEach(button=>button.disabled=true)
 live.textContent='Đang tải ảnh và nhạc…'
 try{
   edit.querySelectorAll('[data-upload-proof]').forEach(input=>input.remove())
   let total=0
   for(const input of fileInputs){
     for(const file of input.files){
       total+=file.size
       if(file.size>15*1024**2||total>60*1024**2)throw Error('Mỗi tệp tối đa 15 MiB, tổng tối đa 60 MiB.')
     }
   }
   for(const input of fileInputs){
     for(const file of input.files){
       let proof=uploadedFiles.get(file)
       if(!proof){
         const ticket=await fetch(document.body.dataset.prefix+'/admin/uploads',{
           method:'POST',body:new URLSearchParams({token:csrf,field:input.name,filename:file.name,size:String(file.size)})
         })
         if(!ticket.ok)throw Error(ticket.status===403?'Phiên đã hết hạn. Hãy đăng nhập lại.':'Không thể cấp quyền tải tệp. Kiểm tra định dạng hoặc thử lại.')
         const signed=await ticket.json()
         const body=new FormData()
         body.append('cacheControl','300')
         body.append('file',new Blob([file],{type:signed.contentType}),file.name)
         const result=await fetch(signed.url,{method:'PUT',body})
         if(!result.ok)throw Error('Tải tệp chưa thành công. Kiểm tra kết nối và dung lượng kho lưu trữ rồi thử lại.')
         proof=signed.proof
         uploadedFiles.set(file,proof)
       }
       const hidden=document.createElement('input')
       hidden.type='hidden'
       hidden.name='uploaded_'+input.name
       hidden.value=proof
       hidden.dataset.uploadProof='1'
       edit.append(hidden)
     }
   }
   controls.forEach((input,i)=>input.disabled=previousDisabled[i])
   buttons.forEach(button=>button.disabled=false)
   fileInputs.forEach(input=>input.disabled=true)
   uploadsReady=true
   // The original submit event must finish before requestSubmit can submit
   // again. Without a new task, saves with no new files are ignored by browsers.
   await new Promise(resolve=>setTimeout(resolve,0))
   // Preserve the clicked draft/publish action and use the normal redirect flow.
   edit.requestSubmit(submitter)
   if(dirty){
     uploadsReady=false
     fileInputs.forEach(input=>input.disabled=previousDisabled[controls.indexOf(input)])
   }
 }catch(error){
   controls.forEach((input,i)=>input.disabled=previousDisabled[i])
   buttons.forEach(button=>button.disabled=false)
   live.textContent=error.message
   alert(error.message)
 }finally{uploading=false}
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

document.querySelector('#floral-preset').onclick=()=>{
 edit.elements.fx_particles.value='mixed'
 edit.elements.fx_amount.value='light'
 edit.elements.fx_speed.value='slow'
 for(const key of ['reveal','fireworks','hearts','auto_scroll','cover_slideshow','gallery','music_on_open','music_button']){
   edit.elements['fx_'+key].checked=true
 }
 change({name:'fx_particles'})
}

const agendaList=document.querySelector('#agenda-list')
function validateAgenda(group){
 const get=key=>group.querySelector('[name=agenda_'+key+']')
 const enabled=['date','time','welcome','venue','address','maps','lunar'].some(k=>get(k).value.trim())
 get('date').required=get('time').required=enabled
}
function refreshAgenda(){
 const entries=[...agendaList.children]
 entries.forEach((el,i)=>{
   el.querySelector('legend').textContent='Sự kiện '+(i+1)
   el.querySelector('[data-agenda=up]').disabled=i===0
   el.querySelector('[data-agenda=down]').disabled=i===entries.length-1
   el.querySelector('[data-agenda=remove]').disabled=entries.length===1
   validateAgenda(el)
 })
}
document.querySelector('#add-agenda').onclick=()=>{
 if(agendaList.children.length>=30)return
 const fragment=document.querySelector('#agenda-template').content.cloneNode(true)
 const item=fragment.querySelector('.agenda-entry')
 const id='event-'+crypto.randomUUID()
 item.dataset.id=id
 item.querySelector('[name=agenda_id]').value=id
 item.querySelector('[name=schedule_main]').value=id
 agendaList.append(fragment)
 refreshAgenda()
 item.querySelector('[name=agenda_title]').focus()
 change({name:'schedule_heading'})
}
agendaList.addEventListener('input',e=>validateAgenda(e.target.closest('.agenda-entry')))
agendaList.addEventListener('click',e=>{
 const action=e.target.closest('[data-agenda]')?.dataset.agenda
 if(!action)return
 const item=e.target.closest('.agenda-entry')
 if(action==='up'&&item.previousElementSibling)item.previousElementSibling.before(item)
 if(action==='down'&&item.nextElementSibling)item.nextElementSibling.after(item)
 if(action==='remove'&&agendaList.children.length>1){
   const wasMain=item.querySelector('[name=schedule_main]').checked
   item.remove()
   if(wasMain)agendaList.querySelector('[name=schedule_main]').checked=true
 }
 refreshAgenda()
 change({name:'schedule_heading'})
})
refreshAgenda()
