const get=id=>document.getElementById(id);
const section=document.querySelector("section");
const tell=text=>get("note").textContent=text;
async function init(){
  const job=await browser.runtime.sendMessage({action:"status"});
  if(!job)return tell("暂无任务，请从 MCP 客户端发起。");
  section.hidden=false;
  get("q").value=job.question;
  get("draft").hidden=job.read;
  tell(job.read?"只读任务，请复制已有回答，不要再发送问题。":"待处理的新问题");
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
