const $=id=>document.getElementById(id);
const esc=s=>String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const api=async(url,options={})=>{const r=await fetch(url,options);return r.json()};

async function stats(){
  const s=await api("/api/stats");
  $("total").textContent=s.total;$("strong").textContent=s.strong_matches;$("emailed").textContent=s.emailed;
}

async function loadJobs(){
  const d=await api("/api/jobs?limit=100&min_score="+$("score").value);
  $("jobs").innerHTML=d.jobs.length?d.jobs.map(j=>`
    <article class="job">
      <div class="jobtop"><div><h3>${esc(j.title)}</h3>
      <small>${esc(j.company)} · ${esc(j.location)} · ${esc(j.job_type)}</small></div>
      <span class="score">${j.match_score}/100</span></div>
      <p class="reason">${esc(j.match_reasons)}</p>
      <div class="actions">
        <a href="${esc(j.url)}" target="_blank" rel="noopener">View original job ↗</a>
        <button class="secondary job-action" data-id="${j.id}" data-action="save">Save</button>
        <button class="secondary job-action" data-id="${j.id}" data-action="details">Analyze</button>
      </div>
      <small>Source: ${esc(j.source)} · Posted: ${esc(j.posted_at)}</small>
    </article>`).join(""):'<p class="empty">No jobs at this filter. Run a search to collect opportunities.</p>';
}

async function connectionStatus(){
  const s=await api("/api/status");
  if(s.ai_configured!==undefined){
    $("aiStatus").textContent=s.groq_configured?"Groq: configured":"Groq: missing";
  }
  $("emailStatus").textContent=s.email_configured?"Email: configured":"Email: missing";
  $("aiStatus").onclick=async()=>{const r=await api("/api/ai/test");alert(r.connected?`Groq connected (${esc(r.model||"model")})`:r.reason)};
  $("emailStatus").onclick=async()=>{const r=await api("/api/email/test");alert(r.connected?r.reason:r.reason)};
}

$("search").onclick=async()=>{
  $("notice").textContent="Searching job sources…";$("search").disabled=true;
  try{
    const d=await api("/api/search",{method:"POST"});
    $("notice").textContent=`Search complete: ${d.fetched} jobs fetched. ${d.saved_or_updated} valid listings saved. ${d.source_errors.length} source errors.`;
    await stats();await loadJobs();await loadNotifications();
  }catch(e){$("notice").textContent="Search failed. Check the server terminal."}
  finally{$("search").disabled=false};
};
$("email").onclick=async()=>{
  $("notice").textContent="Sending email digest…";
  const d=await api("/api/email-digest",{method:"POST"});
  $("notice").textContent=d.sent?`Email sent: ${d.count} jobs.`:d.reason;
  await stats();
};
$("score").onchange=loadJobs;

document.querySelectorAll(".tab").forEach(tab=>tab.onclick=()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));
  document.querySelectorAll(".panel").forEach(x=>x.classList.remove("active"));
  tab.classList.add("active");$(tab.dataset.tab+"Panel").classList.add("active");
  if(tab.dataset.tab==="profile")loadProfile();
  if(tab.dataset.tab==="resume")loadResumes();
  if(tab.dataset.tab==="applications")loadApplications();
  if(tab.dataset.tab==="documents")loadDocuments();
  if(tab.dataset.tab==="analytics")loadHistory();
  if(tab.dataset.tab==="notifications")loadNotifications();
});

async function loadProfile(){
  const p=await api("/api/profile");
  const form=$("profileForm");
  ["name","email","phone","summary","skills","preferences"].forEach(k=>form.elements[k].value=p[k]||"");
}
$("profileForm").onsubmit=async e=>{
  e.preventDefault();const f=new FormData(e.target);
  const p=await api("/api/profile",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.fromEntries(f))});
  alert("Profile saved.");
};

$("resumeUpload").onsubmit=async e=>{
  e.preventDefault();const r=await api("/api/resume",{method:"POST",body:new FormData(e.target)});
  $("resumeNotice").textContent=r.saved?`Resume saved. ${r.analysis?.skills?.length||0} skills detected.`:r.reason;
  await loadResumes();
};
$("resumeText").onsubmit=async e=>{
  e.preventDefault();const f=new FormData(e.target);
  const r=await api("/api/resume/text",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:f.get("name"),text:f.get("text")})});
  $("resumeNotice").textContent=r.saved?`Resume saved. ${r.analysis?.skills?.length||0} skills detected.`:r.reason;
  await loadResumes();
};
async function loadResumes(){
  const d=await api("/api/resumes");
  $("resumes").innerHTML=d.resumes.length?d.resumes.map(r=>`<article class="card"><h3>${esc(r.name)}</h3><small>${esc(r.file_name)} · ${esc(r.created_at)}</small><p>${esc(r.skills)}</p></article>`).join(""):"<p class=\"empty\">No resumes added.</p>";
}

async function loadApplications(){
  const d=await api("/api/applications");
  $("applications").innerHTML=d.applications.length?d.applications.map(a=>`
    <article class="card"><h3>${esc(a.title)}</h3><small>${esc(a.company)} · ${esc(a.location)}</small>
    <label>Status<select data-app="${a.job_id}" class="app-status">${["saved","researched","applied","screening","interview","offer","rejected","withdrawn"].map(s=>`<option ${a.status===s?"selected":""}>${s}</option>`).join("")}</select></label>
    <label>Follow-up<input data-follow="${a.job_id}" type="datetime-local" value="${esc(a.follow_up_at||"")}"></label>
    <label>Recruiter<input data-recruiter="${a.job_id}" value="${esc(a.recruiter||"")}"></label>
    <textarea data-notes="${a.job_id}" rows="3">${esc(a.notes||"")}</textarea>
    <button class="save-application" data-id="${a.job_id}">Save application</button></article>`).join(""):"<p class=\"empty\">No application records.</p>";
}
$("refreshApplications").onclick=loadApplications;

async function loadDocuments(){
  const d=await api("/api/documents");
  $("documents").innerHTML=d.documents.length?d.documents.map(x=>`<article class="card"><h3>${esc(x.title)}</h3><small>${esc(x.kind)} · ${esc(x.created_at)}</small><pre>${esc(x.content)}</pre></article>`).join(""):"<p class=\"empty\">No documents generated.</p>";
}
async function loadHistory(){
  const d=await api("/api/search-history");
  $("history").innerHTML=d.runs.length?d.runs.map(r=>`<article class="card"><b>${esc(r.status)}</b><small>${esc(r.started_at)} → ${esc(r.finished_at)}</small><p>Fetched ${r.fetched||0}, saved ${r.saved||0}. ${esc(r.source_errors)}</p></article>`).join(""):"<p class=\"empty\">No searches yet.</p>";
}
async function loadNotifications(){
  const d=await api("/api/notifications");
  $("notifications").innerHTML=d.notifications.length?d.notifications.map(n=>`<article class="card ${n.read?"read":""}" data-notification="${n.id}"><h3>${esc(n.title)}</h3><p>${esc(n.message)}</p><small>${esc(n.created_at)}</small></article>`).join(""):"<p class=\"empty\">No notifications.</p>";
}

$("jobs").onclick=async e=>{
  const button=e.target.closest(".job-action");if(!button)return;
  const id=button.dataset.id;
  if(button.dataset.action==="save"){
    const r=await api("/api/jobs/"+id+"/save",{method:"POST"});button.textContent=r.saved?"Saved":"Unsaved";
  }else{
    const match=await api("/api/jobs/"+id+"/match",{method:"POST"});
    const jobCard=button.closest(".job");
    const letter=await api("/api/jobs/"+id+"/cover-letter",{method:"POST"});
    const recruiter=await api("/api/jobs/"+id+"/recruiter-message",{method:"POST"});
    $("jobDialogBody").innerHTML=`<h2>AI job analysis</h2><p><b>Score:</b> ${match.score}/100</p><p>${esc(match.summary||"")}</p><p>${esc((match.reasons||[]).join("; "))}</p><h3>Cover letter</h3><pre>${esc(letter.content||"")}</pre><h3>Recruiter message</h3><pre>${esc(recruiter.content||"")}</pre>`;
    $("jobDialog").showModal();
  }
};
$("closeDialog").onclick=()=>$("jobDialog").close();

document.addEventListener("click",async e=>{
  const b=e.target.closest(".save-application");if(!b)return;
  const id=b.dataset.id;
  const status=document.querySelector(`[data-app="${id}"]`).value;
  const follow_up=document.querySelector(`[data-follow="${id}"]`).value;
  const recruiter=document.querySelector(`[data-recruiter="${id}"]`).value;
  const notes=document.querySelector(`[data-notes="${id}"]`).value;
  await api("/api/applications/"+id,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({status,follow_up_at:follow_up,recruiter,notes})});
  alert("Application saved.");
});

stats();loadJobs();connectionStatus();loadNotifications();
