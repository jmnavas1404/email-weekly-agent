const fmt=iso=>iso?new Date(iso).toLocaleString("es",{dateStyle:"medium",timeStyle:"short"}):"sin datos";
async function meta(){try{const r=await fetch("reports/meta.json",{cache:"no-store"});return await r.json()}catch(e){return{}}}
async function fillCards(){const m=await meta();for(const k of["email","investment","jobs"]){const el=document.getElementById("u-"+k);if(el)el.textContent="Actualizado: "+fmt(m[k]?.updated_at)}}
async function fillInfo(k){const m=await meta(),i=document.getElementById("info");if(m[k]?.updated_at)i.textContent+=" · Última actualización: "+fmt(m[k].updated_at)}
