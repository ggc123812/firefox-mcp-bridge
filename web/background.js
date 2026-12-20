const site = "https://chatgpt.com";
const validPath = p => /^\/c\/[a-zA-Z0-9_-]+$/.test(p);
let active = null;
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
    if(active && (await api("/alive")).id !== active.id) active=null;
    if(!active) {
      const job=await api("/next?v=3");
      if(job.id) {
        const path=job.readPath||job.askPath||"/";
        if(path!=="/"&&!validPath(path)) throw Error("无效路径");
        active={...job,path};
        const tabs=path==="/"?[]:(await browser.tabs.query({})).filter(t=>t.url?.split(/[?#]/)[0]===site+path);
        const tab=tabs.length===1?await browser.tabs.update(tabs[0].id,{active:true}):
          await browser.tabs.create({url:site+path,active:true});
        active.tabId=tab.id;
      }
    }
    badge(active?"1":"");
  } catch {badge("!")}
  finally {setTimeout(poll,1500)}
}

// Runs only after a user click. Does not read conversation messages or click Send.
function fillDraft(question,origin,path) {
  if(location.origin!==origin||location.pathname!==path) return "页面地址已变化，未填写";
  const box=Array.from(document.querySelectorAll('#prompt-textarea,main form textarea,main form [contenteditable=true]'))
    .find(e=>e.getClientRects().length&&(e.isContentEditable||e.tagName==="TEXTAREA"));
  if(!box)return "找不到输入框，请从面板复制问题";
  const value=()=> (box.value??box.innerText??"").trim();
  if(value())return "已保留现有草稿";
  box.focus();
  if(box.tagName==="TEXTAREA"){
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value").set.call(box,question);
    box.dispatchEvent(new Event("input",{bubbles:true}));
  } else document.execCommand("insertText",false,question);
  return value()===question?"问题已填入，请在网页核对后发送":"请在网页核对草稿，必要时手动粘贴";
}

browser.runtime.onMessage.addListener(async (msg,sender)=>{
  if(sender.url!==browser.runtime.getURL("popup.html"))return;
  const job=active;
  if(msg.action==="status")return job?{id:job.id,question:job.question||job.expected,read:!!job.readPath}:null;
  if(!job||job.id!==msg.id||(await api("/alive")).id!==job.id)throw Error("任务已过期");
  if(msg.action==="cancel"){
    await api("/result",{id:job.id,error:"用户取消回传"});
  }else{
    const tab=await browser.tabs.get(job.tabId);
    const u=new URL(tab.url);
    if(u.origin!==site||(job.path!=="/"&&u.pathname!==job.path))throw Error("请返回任务对应的 ChatGPT 标签页");
    if(msg.action==="draft"&&!job.readPath){
      const args=[job.question,site,job.path].map(v=>JSON.stringify(v)).join(",");
      const [note]=await browser.tabs.executeScript(tab.id,{code:"("+fillDraft.toString()+")("+args+")"});
      return note;
    }
    if(msg.action!=="return"||!msg.text?.trim())throw Error("请先粘贴回答");
    if(new TextEncoder().encode(msg.text).length>100000)throw Error("回答过长，请缩短后重试");
    await api("/result",{id:job.id,answer:msg.text.trim(),path:validPath(u.pathname)?u.pathname:null,source:"user-paste"});
  }
  if(active===job)active=null;
  badge("");
  return "本机已收到";
});
poll();
