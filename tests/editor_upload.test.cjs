const {test}=require('node:test')
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const vm=require('node:vm')

const source=readFileSync('static/editor.js','utf8')
const submitCode=source.slice(source.indexOf('let uploading=false'),source.indexOf('window.onbeforeunload'))

function editor(remote=true, fail=false){
 const input={type:'file',name:'cover',files:[new Blob(['photo'],{type:'image/jpeg'})],disabled:false}
 input.files[0].name='cover.jpg'
 const token={name:'token',value:'csrf',disabled:false}
 const fields=[token,input]
 fields.token=token
 const button={name:'action',value:'draft',disabled:false}
 const hidden=[]
 const calls=[]
 let submits=0
 const edit={elements:fields,
   querySelectorAll:selector=>selector==='input[type=file]'?[input]:[],
   append:field=>hidden.push(field),
   requestSubmit:submitter=>{
     assert.equal(submitter,button)
     const event={submitter,preventDefault(){throw Error('Final submit must proceed')}}
     edit.onsubmit(event)
     assert.equal(input.disabled,true,'file bytes must be excluded from final form')
     assert.equal(token.disabled,false,'CSRF token must be included')
     submits++
   }
 }
 const context={edit,dirty:true,live:{},WeakMap,Blob,FormData,URLSearchParams,setTimeout,
   document:{body:{dataset:{remoteMedia:remote?'1':'0',prefix:'/c/test'}},
     querySelectorAll:()=>[button],createElement:()=>({dataset:{}})},
   alert:()=>{},fetch:async(url,options)=>{
     calls.push({url,options})
     if(fail)return {ok:false,status:502}
     return calls.length===1?{ok:true,json:async()=>({url:'https://storage.example/upload',proof:'signed-proof',contentType:'image/jpeg'})}:{ok:true}
   }
 }
 vm.createContext(context)
 vm.runInContext(submitCode,context)
 return {edit,input,token,button,context,hidden,calls,get submits(){return submits}}
}

test('direct upload preserves draft action and submits no file bytes to Flask',async()=>{
 const fixture=editor()
 let prevented=false
 await fixture.edit.onsubmit({submitter:fixture.button,preventDefault(){prevented=true}})
 assert.equal(prevented,true)
 assert.equal(fixture.calls.length,2)
 assert.equal(fixture.calls[0].options.body.get('token'),'csrf')
 assert.equal(fixture.calls[1].options.method,'PUT')
 assert.equal(fixture.hidden[0].name,'uploaded_cover')
 assert.equal(fixture.hidden[0].value,'signed-proof')
 assert.equal(fixture.submits,1)
 assert.equal(fixture.context.dirty,false)
})

test('upload failure restores editable controls and keeps unsaved changes',async()=>{
 const fixture=editor(true,true)
 await fixture.edit.onsubmit({submitter:fixture.button,preventDefault(){}})
 assert.equal(fixture.input.disabled,false)
 assert.equal(fixture.token.disabled,false)
 assert.equal(fixture.button.disabled,false)
 assert.equal(fixture.submits,0)
 assert.equal(fixture.context.dirty,true)
})

test('local Docker form keeps native multipart submission',async()=>{
 const fixture=editor(false)
 await fixture.edit.onsubmit({submitter:fixture.button,preventDefault(){throw Error('Must not intercept local form')}})
 assert.equal(fixture.calls.length,0)
 assert.equal(fixture.input.disabled,false)
 assert.equal(fixture.context.dirty,false)
})

test('publishing effect changes with no new files submits on a later task',async()=>{
 const fixture=editor()
 fixture.input.files=[]
 fixture.button.value='publish'
 const pending=fixture.edit.onsubmit({submitter:fixture.button,preventDefault(){}})
 assert.equal(fixture.submits,0,'do not re-enter the original browser submit event')
 await pending
 assert.equal(fixture.calls.length,0,'no storage calls are needed for effect changes')
 assert.equal(fixture.submits,1)
 assert.equal(fixture.button.value,'publish')
 assert.equal(fixture.context.dirty,false)
})
