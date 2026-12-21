const get=id=>document.getElementById(id);
const section=document.querySelector("section");
const tell=text=>get("note").textContent=text;
async function init(){
  const auto=get("auto");
  auto.checked=await browser.runtime.sendMessage({action:"auto"});
  auto.disabled=false;
  auto.onchange=async()=>{
    auto.disabled=true;
    try{
      auto.checked=await browser.runtime.sendMessage({action:"auto",enabled:auto.checked});
      tell(auto.checked?"后续问题将自动发送":"已关闭自动发送");
    }catch(e){auto.checked=!auto.checked;tell(e.message)}
    finally{auto.disabled=false}
  };
  const command=(await browser.commands.getAll()).find(c=>c.name==="return-selection");
  get("shortcut").textContent=command?.shortcut
    ?"选中回答后按 "+command.shortcut+" 直接回传选中文字和对话路径，无需打开面板。"
    :"可在 Firefox 的扩展快捷键设置中分配回传快捷键。";
  const job=await browser.runtime.sendMessage({action:"status"});
  if(!job)return tell("暂无任务，请从 MCP 客户端发起。");
  section.hidden=false;
  get("q").value=job.question;
  get("draft").hidden=job.read;
  tell(job.note || (job.read?"只读任务，请选中已有回答，不要再发送问题。":"正在准备草稿，请核对后在网页发送。"));
  const answer=get("answer");
  let edited=false;
  answer.oninput=()=>{edited=true};
  browser.runtime.sendMessage({action:"selection",id:job.id}).then(text=>{
    if(text && !edited && !answer.value){
      answer.value=text;
      tell("已带入选中文字，请核对后点击「确认回传」。");
    }
  }).catch(e=>tell(e.message));
  for(const button of section.querySelectorAll("button")){
    button.onclick=async()=>{
      button.disabled=true;
      try{
        const action=button.id;
        const text=action==="return"?get("answer").value:"";
        tell(await browser.runtime.sendMessage({action,id:job.id,text}));
        if(action!=="draft")section.hidden=true;
      }catch(e){tell(e.message)}
      finally{button.disabled=false}
    };
  }
}
init().catch(e=>tell(e.message));
