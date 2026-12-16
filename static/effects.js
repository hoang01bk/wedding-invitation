(()=>{
 const fx=JSON.parse(document.body.dataset.effects||'{}')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const live=document.body.dataset.live==='true'
 const motion=()=>!reduced.matches&&!document.hidden&&!document.querySelector('dialog[open]')
 let opened=false,scrolling=false,position=0,last=0,raf=0
 const toolbar=document.createElement('div')
 toolbar.className='effect-tools'
 const controls=toolbar.attachShadow({mode:'open'})
 const controlStyles=document.createElement('style')
 controlStyles.textContent=`
 :host{color-scheme:light}
 .controls{position:relative;height:48px;pointer-events:none}
 button{all:unset;box-sizing:border-box;position:absolute;bottom:0;display:grid;place-items:center;width:48px;height:48px;padding:0;margin:0;color:#765a44;background:rgba(255,252,246,.94);border:1px solid rgba(194,162,122,.75);border-radius:50%;box-shadow:0 8px 22px -8px rgba(94,66,44,.45);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);cursor:pointer;pointer-events:auto;touch-action:manipulation;-webkit-tap-highlight-color:transparent;transition:background .2s,transform .2s}
 button[data-control=music]{right:0}
 button[data-control=hearts]{right:58px}
 .no-music button[data-control=hearts]{right:0}
 button[data-control=scroll]{left:0}
 button svg{display:block;width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;pointer-events:none}
 button[data-control=hearts] svg path:first-child{fill:rgba(196,140,120,.2);stroke:#a8665a}
 button[data-control=hearts] svg .spark{stroke:#c2a27a}
 button[aria-pressed=true]{background:rgba(255,252,246,.94);color:#765a44}
 button:disabled{opacity:.45;cursor:default}
 button:focus-visible{outline:2px solid #b5946d;outline-offset:4px}
 button:active:not(:disabled){transform:scale(.95)}
 .icon-music{animation:control-disc-spin 4s linear infinite}
 .icon-mute{color:#7d6a58}
 @keyframes control-disc-spin{to{transform:rotate(360deg)}}
 .status{position:absolute;bottom:58px;left:50%;transform:translateX(-50%);width:min(270px,80vw);font:13px/1.5 sans-serif;background:#fffdf5;color:#795c43;border-radius:10px;padding:8px 12px;text-align:center;box-shadow:0 3px 14px #3d281b1c}
 .status:empty{display:none}
 @media(hover:hover){button:hover:not(:disabled){background:#fff}}
 @media(prefers-reduced-motion:reduce){button:active:not(:disabled){transform:none}svg{animation:none!important}}
 `
 const controlRow=document.createElement('div')
 controlRow.className='controls'
 controlRow.setAttribute('role','group')
 controlRow.setAttribute('aria-label','Điều khiển thiệp')
 const controlStatus=document.createElement('div')
 controlStatus.className='status';controlStatus.setAttribute('role','status')
 controls.append(controlStyles,controlRow,controlStatus)
 const icons={
   heart:'<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/><path class="spark" d="M19 2v4M17 4h4"/>',
   play:'<path d="M12 4v13M7 12l5 5 5-5M6 21h12"/>',
   pause:'<path d="M9 5v14M16 5v14"/>',
   music:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.3"/><path d="M12 6a6 6 0 0 1 6 6M6 12a6 6 0 0 0 6 6"/>',
   mute:'<path d="M9 18V6l11-3v7M9 10l6-1.5M15 15l6 6M21 15l-6 6"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/>'
 }
 function paint(btn,label,icon,pressed){
   btn.title=btn.ariaLabel=label
   btn.innerHTML='<svg class="icon-'+icon+'" viewBox="0 0 24 24" aria-hidden="true">'+icons[icon]+'</svg>'
   if(pressed!==undefined)btn.setAttribute('aria-pressed',String(pressed))
 }
 function button(key,label,icon,action){
   const btn=document.createElement('button')
   btn.type='button';btn.dataset.control=key
   paint(btn,label,icon)
   btn.onclick=action
   controlRow.append(btn)
   return btn
 }
 const music=document.querySelector('#wedding-music')
 let musicButton
 if(music&&fx.music_button!==false){
   musicButton=button('music','Bật nhạc','mute',async()=>{
     controlStatus.textContent=''
     if(!music.paused){music.pause();return}
     try{await music.play()}catch{controlStatus.textContent='Chưa phát được nhạc. Vui lòng thử lại.'}
   })
   const syncMusic=()=>paint(musicButton,music.paused?'Bật nhạc':'Tắt nhạc',music.paused?'mute':'music',!music.paused)
   for(const event of ['play','pause','ended','error'])music.addEventListener(event,syncMusic)
   syncMusic()
 }
 function animationFinished(node){node.addEventListener('animationend',()=>node.remove(),{once:true})}
 function hearts(event){
   if(reduced.matches)return
   const rect=event.currentTarget.getBoundingClientRect()
   for(let n=0;n<9;n++){
     const heart=document.createElement('i')
     heart.className='floating-heart';heart.textContent='♥'
     heart.style.cssText='left:'+rect.left+'px;top:'+rect.top+'px;--drift:'+((Math.random()-.5)*170)+'px;--spin:'+((Math.random()-.5)*90)+'deg;animation-delay:'+n*.04+'s'
     document.body.append(heart);animationFinished(heart)
   }
 }
 if(fx.hearts)button('hearts','Thả tim','heart',hearts)
 function stopScroll(){
   scrolling=false;last=0
   if(scrollButton)paint(scrollButton,'Bật tự cuộn','play',false)
 }
 function startScroll(){
   if(reduced.matches)return
   position=window.scrollY;last=0;scrolling=true
   paint(scrollButton,'Dừng tự cuộn','pause',true)
 }
 const scrollButton=fx.auto_scroll?button('scroll','Bật tự cuộn','play',()=>scrolling?stopScroll():startScroll()):null
 if(scrollButton){
   scrollButton.setAttribute('aria-pressed','false')
   if(reduced.matches)scrollButton.disabled=true
 }
 for(const type of ['wheel','touchstart','pointerdown','keydown']){
   window.addEventListener(type,event=>{
     if(type==='wheel'||!event.composedPath().includes(toolbar))stopScroll()
   },{passive:true})
 }
 controlRow.classList.toggle('no-music',!musicButton)
 controlRow.classList.toggle('no-scroll',!scrollButton)
 if(controlRow.childElementCount)document.body.append(toolbar)
 if(fx.particles&&fx.particles!=='none'&&!reduced.matches){
   const rain=document.createElement('div');rain.className='particle-rain';rain.ariaHidden='true'
   const colors=['#a9b88c','#c5cfb1','#cfb38c','#d6b99b']
   function populateRain(){
     const base=fx.amount==='normal'?24:12
     const count=Math.min(72,Math.round(base*Math.max(1,innerWidth/430)))
     rain.replaceChildren()
     for(let n=0;n<count;n++){
       const kind=fx.particles==='mixed'?['leaves','petals','hearts'][n%3]:fx.particles
       const item=document.createElement('i');item.className='falling '+kind
       item.textContent=kind==='hearts'?'♥':''
       item.style.cssText='left:'+((n+Math.random())/count*100)+'%;--sway:'+((Math.random()-.5)*100)+'px;--spin:'+(Math.random()*360+160)+'deg;animation-delay:-'+Math.random()*18+'s;animation-duration:'+(14+Math.random()*12)+'s;color:'+colors[n%4]+';background-color:'+(kind==='hearts'?'transparent':colors[n%4])
       rain.append(item)
     }
   }
   let rainResize
   window.addEventListener('resize',()=>{
     clearTimeout(rainResize)
     rainResize=setTimeout(populateRain,150)
   })
   document.body.append(rain)
   populateRain()
 }
 const revealTargets=document.querySelectorAll('#event>.families,#event>.floral-names,.event-card,#story article,#album .grid a,#rsvp form,#gifts article')
 if(fx.reveal&&!reduced.matches&&'IntersectionObserver' in window){
   const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
     if(entry.isIntersecting){entry.target.classList.add('revealed');observer.unobserve(entry.target)}
   }),{threshold:.08})
   revealTargets.forEach(el=>{el.classList.add('reveal');observer.observe(el)})
   // A short document or browser search must never leave content permanently hidden.
   document.addEventListener('beforematch',()=>revealTargets.forEach(el=>el.classList.add('revealed')))
 }
 const cover=document.querySelector('.cover-image')||document.querySelector('header[style*="--photo"]')
 let slide=0
 if(fx.cover_slideshow&&cover&&!reduced.matches){
   const images=[...new Set(Array.from(document.querySelectorAll('#album img'),el=>el.src))].slice(0,4)
   images.forEach(src=>{
     const layer=document.createElement('div');layer.className='cover-slide';layer.style.backgroundImage='url('+JSON.stringify(src)+')';cover.prepend(layer)
   })
   const layers=cover.querySelectorAll('.cover-slide')
   if(layers.length>1)setInterval(()=>{
     if(!motion())return
     layers.forEach((el,i)=>el.classList.toggle('active',i===slide))
     slide=(slide+1)%layers.length
   },6500)
 }
 let canvas,ctx,sparks=[],lastBurst=0
 if(fx.fireworks&&!reduced.matches){
   canvas=document.createElement('canvas');canvas.className='firework-canvas';canvas.ariaHidden='true'
   document.body.append(canvas);ctx=canvas.getContext('2d')
   const resize=()=>{
     const ratio=Math.min(devicePixelRatio||1,2)
     canvas.width=Math.round(innerWidth*ratio);canvas.height=Math.round(innerHeight*ratio)
     if(ctx)ctx.setTransform(ratio,0,0,ratio,0,0)
     sparks=[]
   }
   resize();window.addEventListener('resize',resize)
 }
 function burst(now){
   if(!ctx)return
   const bursts=innerWidth>=900?3:innerWidth>=600?2:1
   for(let group=0;group<bursts;group++){
     const x=innerWidth*(group+.2+Math.random()*.6)/bursts
     const y=innerHeight*(.18+Math.random()*.35)
     for(let i=0;i<36;i++){
       const angle=i*Math.PI*2/36,speed=25+Math.random()*55
       sparks.push({x,y,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed,life:1.6,color:['#c69855','#dfb15f','#d9c99e'][i%3]})
     }
   }
   lastBurst=now
 }
 function animate(now){
   const dt=Math.min(.045,(now-(animate.prev||now))/1000);animate.prev=now
   if(scrolling&&motion()){
     if(last)position+=(now-last)/1000*(fx.speed==='normal'?42:24)
     window.scrollTo({top:position,behavior:'instant'})
     if(scrollY+innerHeight>=document.documentElement.scrollHeight-2)stopScroll()
     last=now
   }else last=0
   if(ctx){
     ctx.clearRect(0,0,innerWidth,innerHeight)
     if(motion()&&opened){
       if(now-lastBurst>17000)burst(now)
       sparks=sparks.filter(s=>s.life>0)
       for(const s of sparks){
         s.life-=dt;s.x+=s.vx*dt;s.y+=s.vy*dt;s.vy+=18*dt
         ctx.globalAlpha=Math.max(0,s.life/1.6);ctx.fillStyle=s.color
         ctx.beginPath();ctx.arc(s.x,s.y,1.7,0,Math.PI*2);ctx.fill()
       }
       ctx.globalAlpha=1
     }
   }
   if((fx.auto_scroll||ctx)&&!document.hidden)raf=requestAnimationFrame(animate)
 }
 function begin(){
   if(opened)return
   opened=true;lastBurst=performance.now()-15500
   if(fx.auto_scroll&&!live&&!reduced.matches)startScroll()
 }
 const intro=document.querySelector('#intro')
 if(intro?.open)intro.addEventListener('close',begin,{once:true})
 else if(!live)begin()
 document.addEventListener('visibilitychange',()=>{
   document.body.classList.toggle('effects-hidden',document.hidden)
   if(document.hidden){stopScroll();cancelAnimationFrame(raf)}
   else if(fx.auto_scroll||ctx){animate.prev=0;raf=requestAnimationFrame(animate)}
 })
 reduced.addEventListener('change',()=>{if(reduced.matches)stopScroll();if(scrollButton)scrollButton.disabled=reduced.matches})
 if(fx.auto_scroll||ctx)raf=requestAnimationFrame(animate)
 if(fx.music_on_open){
   function play(){
     const audio=document.querySelector('audio')
     if(!audio)return
     audio.play().catch(()=>{})
   }
   if(document.querySelector('#openCard'))document.querySelector('#openCard').addEventListener('click',play,{once:true})
   else document.querySelector('#top')?.addEventListener('pointerup',play,{once:true})
 }

 const album=document.querySelector('#album')
 const links=Array.from(document.querySelectorAll('#album .grid a'))
 const stacked=album?.dataset.layout==='stack'
 let activeIndex=0,renderStack=()=>{}
 if(links.length&&(fx.gallery||stacked))setupAlbum()
 function setupAlbum(){
   const dialog=document.createElement('dialog')
   dialog.className='photo-viewer'
   dialog.innerHTML='<div class="viewer-bar"><span aria-live="polite"></span><button type="button" class="viewer-grid-toggle">Lưới ảnh</button><button type="button" aria-label="Đóng album">×</button></div><div class="viewer-stage"><button type="button" aria-label="Ảnh trước">‹</button><img alt=""><button type="button" aria-label="Ảnh tiếp theo">›</button></div><div class="viewer-grid" hidden></div><p class="viewer-hint">Vuốt trái hoặc phải để chuyển ảnh</p>'
   document.body.append(dialog)
   const img=dialog.querySelector('.viewer-stage img'),status=dialog.querySelector('.viewer-bar span')
   const grid=dialog.querySelector('.viewer-grid'),stage=dialog.querySelector('.viewer-stage')
   const gridToggle=dialog.querySelector('.viewer-grid-toggle')
   let returnFocus
   function gridMode(on){
     stage.hidden=on;grid.hidden=!on
     gridToggle.textContent=on?'Xem ảnh lớn':'Lưới ảnh'
     dialog.querySelector('.viewer-hint').hidden=on
     status.textContent=on?'Tất cả '+links.length+' ảnh':(activeIndex+1)+' / '+links.length
   }
   function display(n){
     activeIndex=(n+links.length)%links.length
     img.src=links[activeIndex].href;img.alt=links[activeIndex].querySelector('img').alt
     gridMode(false);renderStack()
   }
   function open(n,all,source){
     stopScroll();returnFocus=source;display(n);gridMode(all);dialog.showModal()
   }
   links.forEach((link,i)=>{
     link.onclick=e=>{e.preventDefault();open(i,false,link)}
     const thumb=document.createElement('button')
     thumb.type='button';thumb.className='viewer-thumbnail';thumb.ariaLabel='Xem ảnh '+(i+1)
     const image=link.querySelector('img').cloneNode();image.loading='lazy'
     thumb.append(image);grid.append(thumb)
     thumb.onclick=()=>{display(i);gridToggle.focus({preventScroll:true})}
   })
   dialog.querySelector('[aria-label="Đóng album"]').onclick=()=>dialog.close()
   dialog.querySelector('[aria-label="Ảnh trước"]').onclick=()=>display(activeIndex-1)
   dialog.querySelector('[aria-label="Ảnh tiếp theo"]').onclick=()=>display(activeIndex+1)
   gridToggle.onclick=()=>gridMode(grid.hidden)
   dialog.addEventListener('keydown',e=>{
     if(!grid.hidden)return
     if(e.key==='ArrowRight'){e.preventDefault();display(activeIndex+1)}
     if(e.key==='ArrowLeft'){e.preventDefault();display(activeIndex-1)}
   })
   swipe(img,delta=>display(activeIndex+delta))
   dialog.addEventListener('close',()=>returnFocus?.focus({preventScroll:true}))
   if(stacked)buildStack(open)
 }
 function swipe(element,change){
   let x=0,y=0,blockClickUntil=0
   element.addEventListener('touchstart',e=>{
     x=e.changedTouches[0].clientX;y=e.changedTouches[0].clientY
   },{passive:true})
   element.addEventListener('touchend',e=>{
     const dx=e.changedTouches[0].clientX-x,dy=e.changedTouches[0].clientY-y
     if(Math.abs(dx)>45&&Math.abs(dx)>Math.abs(dy)){blockClickUntil=Date.now()+500;change(dx<0?1:-1)}
   },{passive:true})
   element.addEventListener('click',e=>{
     if(Date.now()<blockClickUntil){e.preventDefault();e.stopPropagation()}
   },true)
 }
 function buildStack(open){
   const shell=document.createElement('div');shell.className='stacked-album'
   shell.setAttribute('role','region');shell.ariaLabel='Album ảnh cưới'
   shell.innerHTML='<div class="stack-stage"><div class="stack-images"></div><button type="button" class="stack-prev" aria-label="Ảnh trước trong album">‹</button><button type="button" class="stack-next" aria-label="Ảnh tiếp theo trong album">›</button></div><p class="stack-count" aria-live="polite"></p><button type="button" class="stack-all"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg><span></span></button>'
   const stage=shell.querySelector('.stack-stage'),images=shell.querySelector('.stack-images')
   const count=shell.querySelector('.stack-count'),all=shell.querySelector('.stack-all')
   all.querySelector('span').textContent='Xem tất cả '+links.length+' ảnh'
   const cards=links.map((link,i)=>{
     const card=document.createElement('button')
     card.type='button';card.className='stack-card';card.dataset.index=i
     card.ariaLabel='Mở ảnh '+(i+1)
     const img=document.createElement('img');img.alt=link.querySelector('img').alt;img.draggable=false
     card.append(img);images.append(card)
     card.onclick=()=>{
       if(i===activeIndex)open(i,false,card)
       else{activeIndex=i;renderStack()}
     }
     return card
   })
   renderStack=()=>{
     cards.forEach((card,i)=>{
       let offset=(i-activeIndex+links.length)%links.length
       if(offset>links.length/2)offset-=links.length
       card.dataset.position=offset
       card.tabIndex=offset===0?0:-1
       card.setAttribute('aria-hidden',Math.abs(offset)>2?'true':'false')
       card.setAttribute('aria-current',offset===0?'true':'false')
       if(Math.abs(offset)<=2&&!card.firstElementChild.src)card.firstElementChild.src=links[i].href
     })
     count.textContent=(activeIndex+1)+' / '+links.length
   }
   function move(delta){activeIndex=(activeIndex+delta+links.length)%links.length;renderStack()}
   shell.querySelector('.stack-prev').onclick=()=>move(-1)
   shell.querySelector('.stack-next').onclick=()=>move(1)
   for(const control of shell.querySelectorAll('.stack-prev,.stack-next'))control.disabled=links.length<2
   shell.addEventListener('keydown',e=>{
     if(e.key==='ArrowRight'){e.preventDefault();move(1)}
     if(e.key==='ArrowLeft'){e.preventDefault();move(-1)}
   })
   swipe(stage,move)
   all.onclick=()=>open(activeIndex,true,all)
   album.querySelector('.grid').before(shell)
   album.querySelector('.grid').hidden=true
   renderStack()
 }
})()
