const site = "https://chatgpt.com";
const validPath = p => /^\/c\/[a-zA-Z0-9_-]+$/.test(p);
let active = null;
let autoSend = false;
const badge = text => browser.browserAction.setBadgeText({text});

async function api(route,body) {
  const r = await fetch("http://127.0.0.1:"+port+route,{
    method:body?"POST":"GET", body:body?JSON.stringify(body):undefined,
    headers:{"X-Demo":key}, redirect:"error",credentials:"omit",cache:"no-store",
    signal:AbortSignal.timeout(5000)
  });
  if(!r.ok) throw Error("本机服务 HTTP "+r.status);
  return r.json();
}

async function poll() {
  try {
    const pending=active;
    if(pending && (await api("/alive")).id !== pending.id) finish(pending);
    if(!active) {
      const job=await api("/next?v=3");
      if(job.id) {
        const path=job.readPath||job.askPath||"/";
        if(path!=="/"&&!validPath(path)) throw Error("无效路径");
        active={...job,path,auto:autoSend};
        const tabs=path==="/"?[]:(await browser.tabs.query({})).filter(t=>t.url?.split(/[?#]/)[0]===site+path);
        const tab=tabs.length===1?await browser.tabs.update(tabs[0].id,{active:true}):
          await browser.tabs.create({url:site+path,active:true});
        active.tabId=tab.id;
        installKey(active);
        browser.menus.create({id:active.id,title:"确认回传选中文字给 MCP 客户端",
          contexts:["selection"],documentUrlPatterns:[new URL(site).protocol+"//"+new URL(site).hostname+"/*"]});
        if(!active.readPath) prepare(active);
      }
    }
    badge(active?.failed?"!":active?"1":"");
  } catch {badge("!")}
  finally {setTimeout(poll,1500)}
}

function finish(job) {
  if(active!==job)return;
  active=null;
  browser.menus.remove(job.id);
  browser.tabs.sendMessage(job.tabId,{stopKey:job.id}).catch(()=>{});
  badge("");
}

async function prepare(job){
  let reason="网页尚未就绪";
  for(let i=0;i<75 && active===job && !job.manual;i++){
    await new Promise(resolve=>setTimeout(resolve,400));
    try{
      const tab=await browser.tabs.get(job.tabId);
      if(!tab.active){reason="请切回任务标签页";continue}
      if((await api("/alive")).id!==job.id || active!==job || job.manual)return;
      const note=await draft(job);
      if(note && !note.startsWith("等待")){
        job.note=note;
        if(job.auto && note.startsWith("问题已填入")){
          try{await submitDraft(job)}
          catch{job.note="未确认发送，请先核对网页，勿重复提交"}
        }
        return;
      }
      reason=note||"网页尚未就绪";
    }catch(e){reason=e.message}
  }
  if(active===job && !job.manual)job.note="自动填入暂停："+reason+"。可点击填入网页草稿。";
}

// Only a newly filled draft is eligible. Never retry a click.
async function submitDraft(job){
  function submit(origin,path,question){
    if(location.origin!==origin || location.pathname!==path || document.hidden)
      return "已切换页面，未自动发送";
    const box=document.querySelector("#prompt-textarea");
    const form=box?.closest('form,[data-testid="composer"],#composer-background');
    if(!form || !box.getClientRects().length || (box.value??box.innerText)!==question ||
       (box.isContentEditable && box.textContent!==question))
      return "请手动核对输入框，未自动发送";
    if([...form.querySelectorAll('input[type=file]')].some(e=>e.files.length) ||
       form.querySelector('[data-testid*="attachment"],[data-testid*="file-"],img,video,[aria-label*="移除"],[aria-label*="Remove"]'))
      return "可能存在附件，未自动发送";
    const button=form.querySelector('button[data-testid="send-button"],button[aria-label="发送"],button[aria-label="Send prompt"]');
    if(!button || button.disabled || !button.getClientRects().length ||
       button.getAttribute("aria-disabled")==="true")return "等待发送按钮";
    button.click();
    return "已点击发送，请核对网页，选中回答后按 F8";
  }
  const args=[site,job.path,job.question].map(v=>JSON.stringify(v)).join(",");
  for(let i=0;i<12;i++){
    await new Promise(resolve=>setTimeout(resolve,400));
    if((await api("/alive")).id!==job.id || active!==job || !job.auto || !autoSend || job.manual)return;
    const [note]=await browser.tabs.executeScript(job.tabId,{code:"("+submit.toString()+")("+args+")"});
    if(note!=="等待发送按钮"){job.note=note;return}
  }
  job.note="未找到可用发送按钮，请核对后手动发送";
}

async function draft(job){
  const args=[job.question,site,job.path].map(v=>JSON.stringify(v)).join(",");
  const [note]=await browser.tabs.executeScript(job.tabId,{runAt:"document_end",code:"("+fillDraft.toString()+")("+args+")"});
  return note;
}

// Never submit the form or replace an existing draft.
function fillDraft(question,origin,path) {
  if(location.origin!==origin||location.pathname!==path) return "页面地址已变化，未填写";
  if(path!=="/" && origin==="https://chatgpt.com" &&
     !document.querySelector('main [data-message-author-role],main [data-testid^="conversation-turn-"]'))
    return "等待原对话加载完成，请检查网页是否提示草稿冲突";
  const box=Array.from(document.querySelectorAll('#prompt-textarea,main form textarea,main form [contenteditable=true]'))
    .find(e=>e.getClientRects().length&&(e.isContentEditable||e.tagName==="TEXTAREA"));
  if(!box||box.disabled||box.readOnly)return "等待输入框可用";
  if(document.hidden)return "等待任务标签页可见";
  const value=()=> (box.value??box.innerText??"").trim();
  if(value())return "已保留现有草稿";
  document.getSelection().removeAllRanges();
  box.focus();
  if(value())return "已保留现有草稿";
  if(box.tagName==="TEXTAREA"){
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value").set.call(box,question);
    box.dispatchEvent(new Event("input",{bubbles:true}));
  } else {
    const sel=document.getSelection();
    sel.collapse(box,0);
    document.execCommand("insertText",false,question);
  }
  if(!value())return "等待编辑器就绪";
  return value()===question?"问题已填入，请在网页核对后发送":"请在网页核对草稿，必要时手动粘贴";
}

browser.runtime.onMessage.addListener(async (msg,sender)=>{
  if(msg.action==="task-key" && sender.tab?.id===active?.tabId &&
     sender.frameId===0 && active && msg.id===active.id){
    return handleShortcut("return-selection");
  }
  if(sender.url!==browser.runtime.getURL("popup.html"))return;
  if(msg.action==="auto"){
    if(typeof msg.enabled==="boolean"){
      autoSend=msg.enabled;
      if(!autoSend && active)active.auto=false;
    }
    return autoSend;
  }
  const job=active;
  if(msg.action==="status")return job?{id:job.id,question:job.question||job.expected,note:job.note,read:!!job.readPath}:null;
  if(!job||job.id!==msg.id||(await api("/alive")).id!==job.id)throw Error("任务已过期");
  if(msg.action==="cancel"){
    await api("/result",{id:job.id,error:"用户取消回传"});
  }else{
    const tab=await browser.tabs.get(job.tabId);
    const u=new URL(tab.url);
    if(u.origin!==site||(job.path!=="/"&&u.pathname!==job.path))throw Error("请返回任务对应的 ChatGPT 标签页");
    if(msg.action==="draft"&&!job.readPath){
      job.manual=true;
      return draft(job);
    }
    if(msg.action==="selection"){
      if(!tab.active || !validPath(u.pathname))return "";
      const [text]=await browser.tabs.executeScript(tab.id,{
        code:"location.href==="+JSON.stringify(tab.url)+" ? window.getSelection().toString().trim() : ''"
      });
      if(!text || active!==job)return "";
      if(new TextEncoder().encode(text).length>100000)throw Error("选中文字过长");
      job.preview={text,path:u.pathname};
      return text;
    }
    if(msg.action!=="return"||!msg.text?.trim())throw Error("请先粘贴回答");
    if(new TextEncoder().encode(msg.text).length>100000)throw Error("回答过长，请缩短后重试");
    if(job.preview && job.preview.path!==u.pathname)throw Error("对话已变化，请返回原对话");
    const source=job.preview?.text===msg.text.trim()?"user-selection":"user-paste";
    await api("/result",{id:job.id,answer:msg.text.trim(),path:validPath(u.pathname)?u.pathname:null,source});
  }
  finish(job);
  return "本机已收到";
});
async function returnSelection(info,tab){
  const job=active;
  if(!job||info.menuItemId!==job.id)return;
  try{
    if(tab.id!==job.tabId || info.frameId>0 || !info.selectionText?.trim())
      throw Error("请在任务标签页选中回答");
    const current=await browser.tabs.get(tab.id);
    const url=new URL(current.url);
    if(current.url!==info.pageUrl || url.origin!==site || !validPath(url.pathname) ||
        (job.path!=="/" && url.pathname!==job.path))throw Error("请返回任务对应的对话");
    const answer=info.selectionText.trim();
    if(new TextEncoder().encode(answer).length>100000)throw Error("选中文字过长");
    if((await api("/alive")).id!==job.id || active!==job)return;
    await api("/result",{id:job.id,answer,path:url.pathname,source:"user-selection"});
    finish(job);
  }catch(e){
    if(active===job){job.failed=true;job.note=e.message;badge("!")}
  }
}
browser.menus.onClicked.addListener(returnSelection);

function watchKey(id,expires){
  if(globalThis.bridgeKeyCleanup)globalThis.bridgeKeyCleanup();
  const key=e=>{
    if(!e.isTrusted || e.repeat || e.key!=="F8" || e.altKey || e.ctrlKey ||
       e.shiftKey || e.metaKey || document.hidden || Date.now()>=expires)return;
    const selection=window.getSelection();
    if(!selection || selection.isCollapsed || !selection.toString().trim())return;
    if(selection.anchorNode?.parentElement?.closest('textarea,input,[contenteditable=true]'))return;
    browser.runtime.sendMessage({action:"task-key",id}).catch(cleanup);
  };
  const cleanup=()=>{
    clearTimeout(timer);
    window.removeEventListener("keydown",key,true);
    browser.runtime.onMessage.removeListener(stop);
  };
  const stop=msg=>{if(msg.stopKey===id)cleanup()};
  const timer=setTimeout(cleanup,Math.max(0,expires-Date.now()));
  globalThis.bridgeKeyCleanup=cleanup;
  browser.runtime.onMessage.addListener(stop);
  window.addEventListener("keydown",key,true);
}

async function installKey(job){
  try{
    const commands=await browser.commands.getAll();
    if(active!==job || !commands.some(c=>c.name==="return-selection" && c.shortcut==="F8"))return;
    const args=JSON.stringify(job.id)+","+Number(job.expires*1000);
    await browser.tabs.executeScript(job.tabId,{runAt:"document_end",code:"("+watchKey.toString()+")("+args+")"});
  }catch(e){if(active===job)job.note=e.message}
}
browser.tabs.onUpdated.addListener((id,change)=>{
  if(change.status==="complete" && active?.tabId===id)installKey(active);
});

async function handleShortcut(command){
  const job=active;
  if(command!=="return-selection" || !job?.tabId || job.sending)return;
  job.sending=true;
  try{
    const [tab]=await browser.tabs.query({active:true,lastFocusedWindow:true});
    if(tab?.id!==job.tabId || active!==job)throw Error("请切回任务标签页");
    const url=new URL(tab.url);
    if(url.origin!==site || !validPath(url.pathname) ||
        (job.path!=="/" && url.pathname!==job.path))throw Error("请返回任务对应的对话");
    const [selectionText]=await browser.tabs.executeScript(tab.id,{
      code:"location.href==="+JSON.stringify(tab.url)+" && !document.hidden && !window.getSelection().anchorNode?.parentElement?.closest('textarea,input,[contenteditable=true]') ? window.getSelection().toString().trim() : ''"
    });
    if(!selectionText)throw Error("请先选中网页回答，再按回传快捷键");
    await returnSelection({menuItemId:job.id,pageUrl:tab.url,selectionText},tab);
  }catch(e){
    if(active===job){job.failed=true;job.note=e.message;badge("!")}
  }finally{job.sending=false}
}
browser.commands.onCommand.addListener(handleShortcut);
poll();
