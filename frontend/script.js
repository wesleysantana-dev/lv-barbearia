//LV Barbearia - Agendamento
const API = "";
const SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]; 

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const brl = (v) => "R$ " + Number(v).toFixed(2).replace(".", ",");
const hhmm = (m) => String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
const mins = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
const parse = (s) => {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
};
const dlabel = (s, o) => parse(s).toLocaleDateString("pt-BR", o);
const dur = (m) => (m >= 60 ? Math.floor(m / 60) + "h" + (m % 60 ? String(m % 60).padStart(2, "0") : "") : m + " min");
const opts = (sel, from, to) => {
  let o = "";
  for (let m = from; m <= to; m += 30) o += `<option value="${hhmm(m)}"${hhmm(m) === sel ? " selected" : ""}>${hhmm(m)}</option>`;
  return o;
};
const durOpts = (sel) => {
  let o = "";
  for (let m = 30; m <= 240; m += 30) o += `<option value="${m}"${Number(sel) === m ? " selected" : ""}>${dur(m)}</option>`;
  return o;
};


let tk = "";
try {
  tk = sessionStorage.getItem("lv-tk") || "";
} catch (e) {}
const setTk = (v) => {
  tk = v;
  try {
    v ? sessionStorage.setItem("lv-tk", v) : sessionStorage.removeItem("lv-tk");
  } catch (e) {}
};

const st = {
  view: "book", 
  servs: [], days: [], hours: [], slots: [],
  svcs: [], date: null, time: null, nome: "", tel: "", err: "", busy: false, last: null,
  pw: "", ags: [], exc: [], adminServs: [], aerr: "", aok: "",
  x: { date: "", mode: "closed", abre: "09:00", fecha: "20:30" },
  ns: { nome: "", duracao_min: 30, preco: "" }
};

// Requisições à API
async function api(path, method = "GET", body) {
  const headers = { "Content-Type": "application/json" };
  if (tk) headers.Authorization = "Bearer " + tk;
  let r;
  try {
    r = await fetch(API + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch (e) {
    throw new Error("Sem conexão com o servidor. Tente de novo.");
  }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) {
    if (r.status === 401 && tk) {
      setTk("");
      st.view = "login";
    }
    throw new Error(typeof j.detail === "string" ? j.detail : "Algo deu errado. Confira os dados e tente de novo.");
  }
  return j;
}

const sel = () => st.servs.filter((s) => st.svcs.includes(s.id));
const resumo = () => {
  const o = st.hours.filter((h) => h.aberto).map((h) => SEMANA[h.dia_semana].slice(0, 3) + " " + h.abre + "–" + h.fecha + (h.pausa_ini ? " (intervalo " + h.pausa_ini + "–" + h.pausa_fim + ")" : ""));
  return o.length ? "Atendimento: " + o.join(" · ") : "";
};

async function loadSlots() {
  st.slots = [];
  if (!st.date || !st.svcs.length) return;
  try {
    st.slots = (await api(`/api/disponibilidade?dia=${st.date}&servicos=${st.svcs.join(",")}`)).horarios;
  } catch (e) {
    st.err = e.message;
  }
}

async function refreshPublic() {
  try {
    const [s, h, d] = await Promise.all([api("/api/servicos"), api("/api/horarios"), api("/api/dias?n=7")]);
    st.servs = s.servicos;
    st.hours = h.horarios;
    st.days = d.dias;
    st.svcs = st.svcs.filter((id) => st.servs.some((x) => x.id === id));
    if (!st.days.includes(st.date)) {
      st.date = null;
      st.time = null;
    }
    await loadSlots();
  } catch (e) {
    st.err = e.message;
  }
}

async function openAdmin() {
  if (!tk) {
    st.view = "login";
    st.err = "";
    return render();
  }
  st.view = "admin";
  st.aerr = "";
  st.aok = "";
  render();
  try {
    const [a, h, e, s] = await Promise.all([
      api("/api/admin/agendamentos"),
      api("/api/admin/horarios"),
      api("/api/admin/excecoes"),
      api("/api/admin/servicos")
    ]);
    st.ags = a.agendamentos;
    st.hours = h.horarios;
    st.exc = e.excecoes;
    st.adminServs = s.servicos;
  } catch (e) {
    if (st.view === "admin") st.aerr = e.message;
  }
  render();
}

// ---------- telas ----------
function render() {
  const app = $("#app");
  $("#toggle").textContent = st.view === "admin" || st.view === "login" ? "Voltar ao agendamento" : "Área do barbeiro";
  $("#hours").textContent = resumo();
  if (st.view === "login") return renderLogin(app);
  if (st.view === "admin") return renderAdmin(app);
  if (st.view === "done") return renderDone(app);
  renderBook(app);
}

function renderBook(app) {
  const s = sel();
  let h = '<h2>Serviços</h2><p class="note">Escolha seu visual</p>';
  if (!st.servs.length) h += `<p class="note">${esc(st.err || "Carregando…")}</p>`;
  h += st.servs
    .map((x) => {
      const on = st.svcs.includes(x.id);
      return `<button type="button" class="card${on ? " on" : ""}" aria-pressed="${on}" data-svc="${x.id}"><span>${on ? "✓ " : ""}${esc(x.nome)}<small>${dur(x.duracao_min)}</small></span><strong>${brl(x.preco)}</strong></button>`;
    })
    .join("");

  if (s.length) {
    const d = s.reduce((a, x) => a + x.duracao_min, 0);
    const p = s.reduce((a, x) => a + x.preco, 0);
    h += `<p class="note"><strong>${esc(s.map((x) => x.nome).join(" + "))}</strong><br>${dur(d)} · ${brl(p)}</p><h2>Dia</h2>`;
    h += st.days.length
      ? '<div class="days">' +
        st.days
          .map(
            (x) =>
              `<button type="button" class="chip${x === st.date ? " on" : ""}" data-date="${x}"><strong>${dlabel(x, { weekday: "short" })}</strong><br>${dlabel(x, { day: "2-digit", month: "2-digit" })}</button>`
          )
          .join("") +
        "</div>"
      : '<p class="note">Sem dias disponíveis no momento.</p>';
  }

  if (s.length && st.date) {
    h += "<h2>Horário</h2>";
    h += st.slots.length
      ? '<div class="slots">' +
        st.slots
          .map((x) => `<button type="button" class="slot${x.inicio === st.time ? " on" : ""}" data-time="${x.inicio}"${x.livre ? "" : " disabled"}>${x.inicio}</button>`)
          .join("") +
        "</div>"
      : '<p class="note">Sem horários neste dia.</p>';
  }

  if (s.length && st.date && st.time) {
    h += `<h2>Seus dados</h2>
<input id="nome" placeholder="Seu nome" autocomplete="name" value="${esc(st.nome)}">
<input id="tel" placeholder="WhatsApp com DDD" inputmode="tel" autocomplete="tel" value="${esc(st.tel)}">
<p class="err" id="err">${esc(st.err)}</p>
<button type="button" class="btn" id="go"${st.busy ? " disabled" : ""}>Confirmar ${dlabel(st.date, { weekday: "long" })}, ${st.time}</button>`;
  } else if (st.err && st.servs.length) {
    h += `<p class="err">${esc(st.err)}</p>`;
  }
  app.innerHTML = h;
}

function renderDone(app) {
  const b = st.last;
  const when = dlabel(b.dia, { weekday: "long", day: "2-digit", month: "long" }) + ", às " + b.inicio;
  const zapBtn = b.whatsapp_link
    ? `<a class="btn" href="${esc(b.whatsapp_link)}" target="_blank" rel="noopener">Enviar confirmação pelo WhatsApp</a>`
    : "";
  app.innerHTML = `<p class="ok">Horário reservado</p>
<p>${esc(st.nome)}, te esperamos na ${esc(when)}.<br>${esc(b.servicos.join(" + "))} · ${dur(b.duracao_min)} · ${brl(b.total)}</p>
${zapBtn}
<button type="button" class="btn alt" id="again">Novo agendamento</button>`;
}

function renderLogin(app) {
  app.innerHTML = `<h2>Área do barbeiro</h2>
<input id="pw" type="password" placeholder="Senha" autocomplete="current-password" value="${esc(st.pw)}">
<p class="err">${esc(st.err)}</p>
<button type="button" class="btn" id="login">Entrar</button>`;
}

function servicosAdminHtml() {
  let h = `<h2>Serviços e preços</h2><p class="note">Cadastre quantos serviços quiser, altere nome, duração ou valor e toque em Salvar.</p>
<div class="card" style="display:block;cursor:default">
  <input id="ns-nome" placeholder="Nome do novo serviço (ex: Barba navalhada)" value="${esc(st.ns.nome)}" style="margin-bottom:8px">
  <div class="hrs" style="display:flex;gap:8px;align-items:center;margin-bottom:8px">
    <select id="ns-dur" aria-label="Duração">${durOpts(st.ns.duracao_min)}</select>
    <input id="ns-preco" type="number" step="0.01" min="0" max="1000" inputmode="decimal" placeholder="Preço (ex: 35.00)" value="${esc(st.ns.preco)}">
  </div>
  <button type="button" class="btn" id="sadd">+ Adicionar serviço</button>
</div>`;

  st.adminServs.forEach((s) => {
    h += `<div class="card" style="display:block;cursor:default" data-srow="${s.id}">
  <input data-snome="${s.id}" value="${esc(s.nome)}" placeholder="Nome do serviço" style="margin-bottom:8px">
  <div class="hrs" style="display:flex;gap:8px;align-items:center;margin-bottom:8px">
    <select data-sdur="${s.id}" aria-label="Duração">${durOpts(s.duracao_min)}</select>
    <input data-spreco="${s.id}" type="number" step="0.01" min="0" max="1000" inputmode="decimal" value="${Number(s.preco).toFixed(2)}" aria-label="Preço">
  </div>
  <div style="display:flex;gap:8px;justify-content:space-between;align-items:center">
    <label class="row" style="font-size:14px"><input type="checkbox" data-sativo="${s.id}"${s.ativo ? " checked" : ""}> Visível no site</label>
    <div style="display:flex;gap:8px">
      <button type="button" class="chip on" data-ssave="${s.id}">Salvar</button>
      <button type="button" class="chip" data-sdel="${s.id}">Excluir</button>
    </div>
  </div>
</div>`;
  });
  return h;
}

function agendaHtml() {
  let h = "<h2>Agenda</h2>";
  if (!st.ags.length) h += '<p class="note">Nenhum horário marcado nos próximos 30 dias.</p>';
  let cur = "";
  st.ags.forEach((b) => {
    if (b.dia !== cur) {
      cur = b.dia;
      h += `<h2>${dlabel(b.dia, { weekday: "long", day: "2-digit", month: "2-digit" })}</h2>`;
    }
    h += `<div class="card" style="cursor:default"><span><strong>${b.inicio}</strong> ${esc(b.servicos.map((x) => x.nome).join(" + "))}<small>${esc(b.cliente)} · ${esc(b.telefone)} · ${brl(b.total)}</small></span><button type="button" class="chip" data-del="${b.id}">Cancelar</button></div>`;
  });
  return h;
}

function renderAdmin(app) {
  let h = `<button type="button" class="btn alt" id="logout">Sair da área do barbeiro</button>`;
  if (st.aok) h += `<p class="ok">${esc(st.aok)}</p>`;
  if (st.aerr) h += `<p class="err">${esc(st.aerr)}</p>`;
  h += servicosAdminHtml();
  h += `<h2>Dias e horários de atendimento</h2><p class="note">Marque os dias em que você atende e o horário de cada um. Quem manda é você: pode abrir de segunda a domingo ou fechar qualquer dia.</p>`;
  for (let d = 0; d < 7; d++) {
    const c = st.hours.find((x) => x.dia_semana === d) || { aberto: false };
    h +=
      `<div class="card wk"><label class="row"><input type="checkbox" data-wk="${d}"${c.aberto ? " checked" : ""}> ${SEMANA[d]}</label>` +
      (c.aberto
        ? `<span class="hrs"><select data-wf="${d}" aria-label="Abre">${opts(c.abre, 360, 23 * 60)}</select> às <select data-wt="${d}" aria-label="Fecha">${opts(c.fecha, 390, 23 * 60 + 30)}</select></span>` +
        `<span class="hrs" style="width:100%;margin-top:8px"><span class="note">Intervalo (almoço):</span> <select data-pi="${d}" aria-label="Início do intervalo"><option value=""${c.pausa_ini ? "" : " selected"}>Sem intervalo</option>${opts(c.pausa_ini, mins(c.abre), mins(c.fecha) - 30)}</select> às <select data-pf="${d}" aria-label="Fim do intervalo"${c.pausa_ini ? "" : " disabled"}>${opts(c.pausa_fim, c.pausa_ini ? mins(c.pausa_ini) + 30 : mins(c.abre) + 30, mins(c.fecha))}</select></span>`
        : '<span class="note">Fechado</span>') +
      "</div>";
  }
  const x = st.x;
  h += `<h2>Datas especiais</h2><p class="note">Feriado, folga ou um domingo extra: vale só para a data escolhida.</p>
<input type="date" id="xd" value="${x.date}" min="${new Date().toLocaleDateString("sv-SE")}">
<select id="xm"><option value="closed"${x.mode === "closed" ? " selected" : ""}>Fechar este dia</option><option value="open"${x.mode === "open" ? " selected" : ""}>Abrir neste dia</option></select>`;
  if (x.mode === "open")
    h += `<p class="hrs"><select id="xf">${opts(x.abre, 360, 23 * 60)}</select> às <select id="xt">${opts(x.fecha, 390, 23 * 60 + 30)}</select></p>`;
  h += `<button type="button" class="btn" id="xadd">Salvar data especial</button>`;
  st.exc.forEach((e) => {
    h += `<div class="card" style="cursor:default"><span>${dlabel(e.dia, { weekday: "short", day: "2-digit", month: "2-digit" })}<small>${e.aberto ? "Aberto " + e.abre + " às " + e.fecha : "Fechado"}</small></span><button type="button" class="chip" data-xdel="${e.dia}">Remover</button></div>`;
  });
  h += `<p class="note">Fechar um dia não cancela horários já marcados: cancele na agenda abaixo.</p>` + agendaHtml();
  app.innerHTML = h;
}

// ---------- ações ----------
document.addEventListener("input", (e) => {
  if (e.target.id === "nome") st.nome = e.target.value;
  if (e.target.id === "tel") st.tel = e.target.value;
  if (e.target.id === "pw") st.pw = e.target.value;
  if (e.target.id === "ns-nome") st.ns.nome = e.target.value;
  if (e.target.id === "ns-preco") st.ns.preco = e.target.value;
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.id === "pw") $("#login").click();
});


document.addEventListener("change", async (e) => {
  const t = e.target;
  const d = t.dataset;
  if (t.id === "ns-dur") {
    st.ns.duracao_min = Number(t.value);
    return;
  }
  if (d.pi !== undefined || d.pf !== undefined) {
    const dia = Number(d.pi ?? d.pf);
    const c = st.hours.find((x) => x.dia_semana === dia) || {};
    let pi = c.pausa_ini || null;
    let pf = c.pausa_fim || null;
    if (d.pi !== undefined) {
      pi = t.value || null;
      pf = pi ? (pf && mins(pf) > mins(pi) ? pf : hhmm(Math.min(mins(pi) + 60, mins(c.fecha)))) : null;
    } else {
      pf = t.value;
    }
    try {
      await api(`/api/admin/horarios/${dia}`, "PUT", { aberto: true, abre: c.abre, fecha: c.fecha, pausa_ini: pi, pausa_fim: pf });
      st.hours = (await api("/api/admin/horarios")).horarios;
      st.aerr = "";
      st.aok = pi ? "Intervalo salvo!" : "Intervalo removido!";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (d.wk !== undefined || d.wf !== undefined || d.wt !== undefined) {
    const dia = Number(d.wk ?? d.wf ?? d.wt);
    const c = st.hours.find((x) => x.dia_semana === dia) || {};
    let aberto = !!c.aberto, abre = c.abre || "09:00", fecha = c.fecha || "20:30";
    if (d.wk !== undefined) aberto = t.checked;
    if (d.wf !== undefined) {
      abre = t.value;
      if (mins(fecha) <= mins(abre)) fecha = hhmm(mins(abre) + 30);
    }
    if (d.wt !== undefined) {
      fecha = t.value;
      if (mins(abre) >= mins(fecha)) abre = hhmm(mins(fecha) - 30);
    }
    try {
      let pi = aberto ? c.pausa_ini || null : null;
      let pf = aberto ? c.pausa_fim || null : null;
      if (pi && !(mins(abre) <= mins(pi) && mins(pf) <= mins(fecha))) pi = pf = null; // ficou fora do novo expediente
      await api(`/api/admin/horarios/${dia}`, "PUT", { aberto, abre: aberto ? abre : null, fecha: aberto ? fecha : null, pausa_ini: pi, pausa_fim: pf });
      st.hours = (await api("/api/admin/horarios")).horarios;
      st.aerr = "";
      st.aok = "Horário atualizado!";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (t.id === "xd") st.x.date = t.value;
  else if (t.id === "xm") {
    st.x.mode = t.value;
    render();
  } else if (t.id === "xf") {
    st.x.abre = t.value;
    if (mins(st.x.fecha) <= mins(st.x.abre)) st.x.fecha = hhmm(mins(st.x.abre) + 30);
    render();
  } else if (t.id === "xt") {
    st.x.fecha = t.value;
    if (mins(st.x.abre) >= mins(st.x.fecha)) st.x.abre = hhmm(mins(st.x.fecha) - 30);
    render();
  }
});

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  const d = t.dataset;

  if (t.id === "toggle") {
    if (st.view === "book" || st.view === "done") return openAdmin();
    st.view = "book";
    st.err = "";
    render();
    await refreshPublic();
    return render();
  }
  if (d.svc) {
    const id = Number(d.svc);
    st.svcs = st.svcs.includes(id) ? st.svcs.filter((x) => x !== id) : [...st.svcs, id];
    st.time = null; 
    st.err = "";
    render();
    await loadSlots();
    return render();
  }
  if (d.date) {
    st.date = d.date;
    st.time = null;
    st.err = "";
    render();
    await loadSlots();
    return render();
  }
  if (d.time) {
    st.time = d.time;
    return render();
  }
  if (t.id === "sadd") {
    const nome = ($("#ns-nome")?.value || "").trim();
    const duracao_min = Number($("#ns-dur")?.value || 30);
    const precoRaw = String($("#ns-preco")?.value || "").replace(",", ".");
    const preco = Number(precoRaw);
    if (nome.length < 2) {
      st.aerr = "Digite o nome do serviço (mínimo 2 letras).";
      st.aok = "";
      return render();
    }
    if (!precoRaw || Number.isNaN(preco) || preco < 0) {
      st.aerr = "Digite um preço válido (ex: 35 ou 35.00).";
      st.aok = "";
      return render();
    }
    try {
      const ordem = st.adminServs.length ? Math.max(...st.adminServs.map((x) => x.ordem || 0)) + 1 : 1;
      await api("/api/admin/servicos", "POST", { nome, duracao_min, preco, ativo: true, ordem });
      st.adminServs = (await api("/api/admin/servicos")).servicos;
      st.ns = { nome: "", duracao_min: 30, preco: "" };
      st.aerr = "";
      st.aok = "Serviço adicionado!";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (d.ssave) {
    const id = Number(d.ssave);
    const row = document.querySelector(`[data-srow="${id}"]`);
    const nome = (row.querySelector(`[data-snome="${id}"]`)?.value || "").trim();
    const duracao_min = Number(row.querySelector(`[data-sdur="${id}"]`)?.value || 30);
    const precoRaw = String(row.querySelector(`[data-spreco="${id}"]`)?.value || "").replace(",", ".");
    const preco = Number(precoRaw);
    const ativo = !!row.querySelector(`[data-sativo="${id}"]`)?.checked;
    if (nome.length < 2) {
      st.aerr = "O nome do serviço precisa ter pelo menos 2 letras.";
      st.aok = "";
      return render();
    }
    if (precoRaw === "" || Number.isNaN(preco) || preco < 0) {
      st.aerr = "Informe um preço válido.";
      st.aok = "";
      return render();
    }
    try {
      await api(`/api/admin/servicos/${id}`, "PUT", { nome, duracao_min, preco, ativo });
      st.adminServs = (await api("/api/admin/servicos")).servicos;
      st.aerr = "";
      st.aok = `Serviço "${nome}" atualizado!`;
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (d.sdel) {
    const id = Number(d.sdel);
    const item = st.adminServs.find((x) => x.id === id);
    if (!confirm(`Excluir o serviço "${item ? item.nome : ""}"?`)) return;
    try {
      await api(`/api/admin/servicos/${id}`, "DELETE");
      st.adminServs = (await api("/api/admin/servicos")).servicos;
      st.aerr = "";
      st.aok = "Serviço excluído.";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (d.del) {
    if (!confirm("Cancelar este horário?")) return;
    try {
      await api(`/api/admin/agendamentos/${d.del}/cancelar`, "POST");
      st.ags = (await api("/api/admin/agendamentos")).agendamentos;
      st.aerr = "";
      st.aok = "Agendamento cancelado.";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (t.id === "login") {
    try {
      const j = await api("/api/admin/login", "POST", { senha: st.pw });
      setTk(j.token);
      st.pw = "";
      return openAdmin();
    } catch (err) {
      st.err = err.message;
      return render();
    }
  }
  if (t.id === "logout") {
    setTk("");
    st.view = "book";
    render();
    await refreshPublic();
    return render();
  }
  if (t.id === "xadd") {
    if (!st.x.date) {
      st.aerr = "Escolha a data.";
      st.aok = "";
      return render();
    }
    try {
      const abre = st.x.mode === "open";
      await api(`/api/admin/excecoes/${st.x.date}`, "PUT", { aberto: abre, abre: abre ? st.x.abre : null, fecha: abre ? st.x.fecha : null });
      st.exc = (await api("/api/admin/excecoes")).excecoes;
      st.aerr = "";
      st.aok = "Data especial salva!";
      st.x.date = "";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (d.xdel) {
    try {
      await api(`/api/admin/excecoes/${d.xdel}`, "DELETE");
      st.exc = (await api("/api/admin/excecoes")).excecoes;
      st.aerr = "";
      st.aok = "Data especial removida.";
    } catch (err) {
      st.aerr = err.message;
      st.aok = "";
    }
    return render();
  }
  if (t.id === "again") {
    Object.assign(st, { view: "book", svcs: [], date: null, time: null, slots: [], err: "", nome: "", tel: "" });
    render();
    await refreshPublic();
    return render();
  }
  if (t.id === "go") {
    const nome = $("#nome").value.trim();
    const tel = $("#tel").value.trim();
    if (nome.length < 2) {
      $("#err").textContent = "Digite seu nome.";
      return;
    }
    if (tel.replace(/\D/g, "").length < 10) {
      $("#err").textContent = "Digite o WhatsApp com DDD, por exemplo 85 99999-9999.";
      return;
    }
    st.busy = true;
    st.err = "";
    render();
    try {
      st.last = await api("/api/agendamentos", "POST", { servicos: st.svcs, dia: st.date, inicio: st.time, nome, telefone: tel });
      st.view = "done";
    } catch (err) {
      st.err = err.message;
      st.time = null;
      await loadSlots(); 
    }
    st.busy = false;
    render();
  }
});

(async () => {
  await refreshPublic();
  render();
})();