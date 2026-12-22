// Roda dentro da página do WhatsApp Web. Só LÊ a lista de contatos e os arquivos recebidos; nunca abre conversa,
// nunca lê o texto das mensagens e nunca envia nada. Só devolve ao programa as pessoas que a atendente procurou.
window.SUELI = (() => {
  const TIPOS = {image:'WhatsApp Image Keys', document:'WhatsApp Document Keys'}, DIAS = 7, MAX = 12, LISTA = 15;
  const abrir = () => new Promise((o,e)=>{ const q = indexedDB.open('model-storage'); q.onsuccess = ()=>o(q.result); q.onerror = ()=>e(q.error); });
  const pede = q => new Promise((o,e)=>{ q.onsuccess = ()=>o(q.result); q.onerror = ()=>e(q.error); });
  const jid = x => !x ? '' : typeof x==='string' ? x : x._serialized || (x.user ? x.user+'@'+x.server : '');
  const limpo = t => String(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
  const num = t => String(t||'').split('@')[0].replace(/\D/g,'');
  const fone = n => { const m = n.match(/^55(\d\d)(\d{4,5})(\d{4})$/); return m ? `(${m[1]}) ${m[2]}-${m[3]}` : n ? '+'+n : ''; };
  const serve = m => TIPOS[m.type] && m.mediaKey && m.directPath && !m.isViewOnce && String(m.id).startsWith('false_') && (m.type==='image' || /pdf|image\/(jpe?g|png|webp)/.test(m.mimetype||''));
  async function recentes(db){
    const st = db.transaction('message').objectStore('message'), de = Math.floor(Date.now()/1000) - DIAS*86400;
    let l;                                   // só as últimas 20 mil mensagens, para não pesar num WhatsApp de escritório
    if(st.indexNames.contains('rowId')){ const c = await pede(st.index('rowId').openKeyCursor(null,'prev')); l = c ? await pede(st.index('rowId').getAll(IDBKeyRange.lowerBound(c.key-20000))) : []; }
    else l = await pede(st.getAll());
    return l.filter(m => m.t>=de && serve(m));
  }
  // foto de perfil pequena (96 px), só das pessoas que vão aparecer na lista; sem foto, a tela mostra as iniciais
  async function fotosDe(db, l){
    let th = []; try { th = await pede(db.transaction('profile-pic-thumb').objectStore('profile-pic-thumb').getAll()); } catch(e){}
    const por = {}; th.forEach(x=>{ if(x.previewEurl||x.eurl) por[jid(x.id)] = x.previewEurl||x.eurl; });
    return Promise.all(l.map(async p=>{ const u = p.ids.map(i=>por[i]).find(Boolean); if(!u) return '';
      try { const b = await (await fetch(u)).blob(); if(!/image/.test(b.type) || b.size>200000) return '';
        return await new Promise(o=>{ const r = new FileReader(); r.onload = ()=>o(r.result); r.onerror = ()=>o(''); r.readAsDataURL(b); }); } catch(e){ return ''; } }));
  }
  async function procurar(q, vistos){
    const db = await abrir(), v = new Set(vistos||[]);
    try {
      const [ct, ch, ms] = [await pede(db.transaction('contact').objectStore('contact').getAll()), await pede(db.transaction('chat').objectStore('chat').getAll()), await recentes(db)];
      const hora = {}; ch.forEach(c=>{ hora[jid(c.id)] = c.t; if(c.accountLid) hora[jid(c.accountLid)] = c.t; });
      const arq = {}; ms.forEach(m=>{ if(!v.has(String(m.id))) (arq[jid(m.from)] = arq[jid(m.from)]||[]).push(m); });
      const t = limpo(q), n = num(q), pessoas = new Map();
      for(const c of ct){
        const id = jid(c.id), ph = jid(c.phoneNumber) || (id.endsWith('@c.us')?id:''); if(!/@(c\.us|lid)$/.test(id)) continue;
        const nome = c.name || c.pushname || '', ids = [id, ph].filter(Boolean), quando = Math.max(0,...ids.map(i=>hora[i]||0)), docs = ids.flatMap(i=>arq[i]||[]);
        const bate = !t ? docs.length : n.length>3 ? num(ph).includes(n) : t.split(/\s+/).every(p=>limpo(nome).split(/\s+/).some(x=>x.startsWith(p))) ;
        if(!bate || (!quando && !docs.length)) continue;
        const k = num(ph)||id, a = pessoas.get(k); if(a){ a.docs = [...new Set([...a.docs,...docs])]; a.quando = Math.max(a.quando,quando); if(!a.nome) a.nome = nome; } else pessoas.set(k,{nome, fone:fone(num(ph)), ids, quando, docs});
      }
      // sem nome digitado: os últimos que mandaram arquivo, do mais recente para o mais antigo
      const ult = p => Math.max(0,...p.docs.map(m=>m.t));
      const l = [...pessoas.values()].sort(t ? (a,b)=>b.docs.length-a.docs.length||b.quando-a.quando : (a,b)=>ult(b)-ult(a)).slice(0,LISTA);
      const fotos = await fotosDe(db, l);
      return l.map((p,i)=>({nome:p.nome||p.fone||'Sem nome', fone:p.fone, quando:ult(p)||p.quando, foto:fotos[i], fotos:p.docs.filter(m=>m.type==='image').length, pdfs:p.docs.filter(m=>m.type!=='image').length,
        docs:p.docs.sort((a,b)=>b.t-a.t).slice(0,MAX).reverse().map(m=>String(m.id))}));
    } finally { db.close(); }
  }
  const b64 = s => Uint8Array.from(atob(s), c=>c.charCodeAt(0));
  async function baixar(id){
    const db = await abrir(); let m;
    try { const st = db.transaction('message').objectStore('message'); m = await pede(st.get(id)) || (await recentes(db)).find(x=>String(x.id)===id); } finally { db.close(); }
    if(!m || !serve(m)) throw Error('sumiu');
    const r = await fetch('https://mmg.whatsapp.net'+m.directPath+(m.directPath.includes('?')?'&':'?')+'hash='+encodeURIComponent(String(m.encFilehash).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,''))+'&mms-type='+m.type+'&__wa-mms=');
    if(!r.ok) throw Error(r.status===404||r.status===410||r.status===403?'venceu':'rede'+r.status);
    const cif = new Uint8Array(await r.arrayBuffer()), base = await crypto.subtle.importKey('raw', b64(m.mediaKey), 'HKDF', false, ['deriveBits']);
    const k = new Uint8Array(await crypto.subtle.deriveBits({name:'HKDF', hash:'SHA-256', salt:new Uint8Array(32), info:new TextEncoder().encode(TIPOS[m.type])}, base, 896));
    const chave = await crypto.subtle.importKey('raw', k.slice(16,48), 'AES-CBC', false, ['decrypt']);
    const claro = new Uint8Array(await crypto.subtle.decrypt({name:'AES-CBC', iv:k.slice(0,16)}, chave, cif.slice(0,-10)));
    const h = btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256', claro))));
    if(m.filehash && h!==m.filehash) throw Error('incompleto');
    let s = ''; for(let i=0;i<claro.length;i+=32768) s += String.fromCharCode(...claro.subarray(i,i+32768));
    return {mime:m.mimetype||'image/jpeg', nome:String(m.filename||'').slice(0,120), dados:btoa(s)};
  }
  const resp = {};
  const roda = (k, p) => { p.then(v=>resp[k]={ok:v}, e=>resp[k]={erro:String(e&&e.message||e)}); return k; };
  return {_t:{abrir,pede,recentes,baixar}, procurar:(k,q,v)=>roda(k,procurar(q,v)), baixar:(k,id)=>roda(k,baixar(id)), pega:k=>{ const r = resp[k]; if(r) delete resp[k]; return r||null; }};
})();
