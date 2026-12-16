(()=>{
 const gifts=document.querySelector('#gifts')
 if(!gifts)return
 const content=gifts.querySelector('.gift-content')
 const disclosure=gifts.querySelector('.gift-disclosure')
 const summary=disclosure?.querySelector('summary')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 let dialog,timer
 if(summary){
   dialog=document.createElement('dialog')
   dialog.className='gift-dialog'
   dialog.setAttribute('aria-labelledby','gift-dialog-title')
   dialog.innerHTML='<div class="gift-dialog-header"><h2 id="gift-dialog-title">Hộp quà mừng</h2><button type="button" aria-label="Đóng hộp quà">×</button></div>'
   dialog.append(content)
   document.body.append(dialog)
   summary.setAttribute('aria-haspopup','dialog')
   summary.setAttribute('aria-expanded','false')
   let opening=false
   summary.addEventListener('click',event=>{
     event.preventDefault()
     if(opening)return
     opening=true
     disclosure.classList.add('gift-opening')
     timer=setTimeout(()=>{
       dialog.showModal()
       summary.setAttribute('aria-expanded','true')
       opening=false
     },reduced.matches?0:650)
   })
   dialog.querySelector('button').onclick=()=>dialog.close()
   dialog.addEventListener('close',()=>{
     disclosure.classList.remove('gift-opening')
     summary.setAttribute('aria-expanded','false')
     summary.focus({preventScroll:true})
   })
 }
 const tabs=[...content.querySelectorAll('[role=tab]')]
 if(tabs.length){
   content.querySelector('.gift-tabs').hidden=tabs.length<2
   function select(key,focus=false){
     for(const tab of tabs){
       const active=tab.dataset.account===key
       tab.setAttribute('aria-selected',String(active))
       tab.tabIndex=active?0:-1
       const panel=document.getElementById(tab.getAttribute('aria-controls'))
       panel.hidden=!active
       panel.setAttribute('role','tabpanel')
       panel.setAttribute('aria-labelledby',tab.id)
       if(active&&focus)tab.focus({preventScroll:true})
     }
     content.querySelector('.gift-status').textContent=''
   }
   tabs.forEach((tab,index)=>{
     tab.onclick=()=>select(tab.dataset.account)
     tab.onkeydown=event=>{
       if(!['ArrowRight','ArrowLeft','Home','End'].includes(event.key))return
       event.preventDefault()
       const next=event.key==='Home'?0:event.key==='End'?tabs.length-1:(index+(event.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length
       select(tabs[next].dataset.account,true)
     }
   })
   select(tabs.find(tab=>tab.dataset.account===gifts.dataset.preferredAccount)?.dataset.account||tabs[0].dataset.account)
 }
 content.querySelectorAll('.gift-copy').forEach(button=>{
   button.onclick=async()=>{
     const status=content.querySelector('.gift-status')
     try{
       await navigator.clipboard.writeText(button.dataset.number)
       button.textContent='Đã sao chép'
       status.textContent='Đã sao chép số tài khoản.'
     }catch{
       const field=document.createElement('input')
       field.readOnly=true;field.value=button.dataset.number;field.className='gift-copy-fallback'
       field.ariaLabel='Số tài khoản để sao chép'
       button.parentElement.after(field);field.focus();field.select()
       let copied=false
       try{copied=document.execCommand('copy')}catch{}
       if(copied){field.remove();button.focus({preventScroll:true});button.textContent='Đã sao chép';status.textContent='Đã sao chép số tài khoản.'}
       else status.textContent='Chạm giữ số tài khoản đã chọn để sao chép.'
     }
   }
 })
})()
