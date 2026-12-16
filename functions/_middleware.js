// DayStar site middleware (written by scripts/forms-starter.mjs; rerun it with --force instead of editing).
// - The *.pages.dev copy of the site is never indexed by Google (X-Robots-Tag: noindex), so only the real domain shows in search.
// - When the CRM sets GA_MEASUREMENT_ID on the Cloudflare Pages project, every page gets the Google Analytics tag with
//   phone tap, email tap and form submit events. No tag is added on *.pages.dev.
// - When the CRM sets DS_CHAT_KEY (Growth clients), every page gets the DayStar chat box. Not on *.pages.dev either:
//   the chat box only accepts requests from the client's real domain.
// - When the CRM sets DS_SMS_CONSENT_NAME (Growth clients, once texting is live), every form that posts to /api/contact
//   and has a phone field gets an unticked "I agree to receive texts" checkbox, and a ticked box is sent as sms_consent
//   with the form (even when the page's own script picks the fields). The CRM texts only customers who ticked it.
const CRM = "https://crm.daystardigital.co";

export async function onRequest({ request, next, env }) {
  const res = await next();
  const host = new URL(request.url).hostname;
  const preview = host.endsWith(".pages.dev");
  const html = (res.headers.get("content-type") || "").includes("text/html");
  const id = String(env.GA_MEASUREMENT_ID || "");
  const chatKey = String(env.DS_CHAT_KEY || "");
  const consentName = String(env.DS_SMS_CONSENT_NAME || "").trim();
  const tag = !preview && html && /^G-[A-Z0-9]{4,20}$/.test(id);
  const chat = !preview && html && /^[A-Za-z0-9]{16,64}$/.test(chatKey);
  const consent = !preview && html && consentName.length > 0 && consentName.length <= 80;
  if (!preview && !tag && !chat && !consent) return res;
  const out = new Response(res.body, res);
  if (preview) out.headers.set("X-Robots-Tag", "noindex");
  if (!tag && !chat && !consent) return out;
  let rewriter = new HTMLRewriter();
  if (tag) {
    const snippet = `<script async src="https://www.googletagmanager.com/gtag/js?id=${id}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','${id}');
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href]');if(!a)return;var h=a.getAttribute('href')||'';if(h.indexOf('tel:')===0)gtag('event','phone_click',{link_url:h});else if(h.indexOf('mailto:')===0)gtag('event','email_click',{link_url:h})},true);
document.addEventListener('submit',function(e){var f=e.target;if(!f||f.matches('[role=search]'))return;gtag('event','form_submit',{form_id:f.id||''})},true);</script>`;
    rewriter = rewriter.on("head", { element(el) { el.append(snippet, { html: true }); } });
  }
  if (chat || consent) {
    let bodyEnd = "";
    if (chat) bodyEnd += `<script src="${CRM}/api/v1/chat/${chatKey}/widget.js" async></script>`;
    if (consent) bodyEnd += consentScript(consentName);
    rewriter = rewriter.on("body", { element(el) { el.append(bodyEnd, { html: true }); } });
  }
  return rewriter.transform(out);
}

// The name only ever goes into the page as text (textContent), never as markup, and "<" is escaped so it cannot end the script.
function consentScript(name) {
  const safeName = JSON.stringify(name).replace(/</g, "\\u003c");
  return `<script>(function(){
var NAME=${safeName};
var TEXT='I agree to receive texts from '+NAME+' about my request. Msg & data rates may apply. Reply STOP to opt out.';
var ticked=false;
function add(form){
  if(form.querySelector('[name=sms_consent]'))return;
  if(!form.querySelector('input[type=tel],input[name=phone],input[name*=phone]'))return;
  var label=document.createElement('label');
  label.className='ds-sms-consent';
  label.style.cssText='display:flex;gap:8px;align-items:flex-start;margin:10px 0;font:inherit;font-size:.85em;line-height:1.4;text-align:left;cursor:pointer;color:inherit';
  var box=document.createElement('input');
  box.type='checkbox';box.name='sms_consent';box.value='1';
  box.style.cssText='flex:none;width:auto;min-width:0;margin:.2em 0 0';
  var span=document.createElement('span');
  span.textContent=TEXT;
  label.appendChild(box);label.appendChild(span);
  var button=form.querySelector('button[type=submit],input[type=submit],button:not([type])');
  if(button&&button.parentNode)button.parentNode.insertBefore(label,button);else form.appendChild(label);
}
function run(){var forms=document.querySelectorAll('form[action$="/api/contact"]');for(var i=0;i<forms.length;i++)add(forms[i]);}
run();
document.addEventListener('submit',function(e){
  var box=e.target&&e.target.querySelector?e.target.querySelector('input[name=sms_consent]'):null;
  ticked=!!(box&&box.checked);
},true);
var realFetch=window.fetch;
if(realFetch){window.fetch=function(input,init){
  try{
    var url=typeof input==='string'?input:(input&&input.url)||'';
    if(ticked&&/\\/api\\/contact(\\?|$)/.test(url)&&init&&init.body){
      if(typeof init.body==='string'){var data=JSON.parse(init.body);data.sms_consent='1';init=Object.assign({},init,{body:JSON.stringify(data)});}
      else if(typeof FormData!=='undefined'&&init.body instanceof FormData){init.body.set('sms_consent','1');}
    }
  }catch(_){}
  return realFetch.call(this,input,init);
};}
})();</script>`;
}
