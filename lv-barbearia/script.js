// Número da barbearia no formato 55DDDNÚMERO. Vazio = o cliente escolhe o contato.
const ZAP = "5585999999999";

// Serviços: d = duração em minutos (múltiplos de 30), p = preço em reais
const SERVICES = [
  { id: "corte", n: "Corte social", d: 30, p: 20 },
  { id: "degrade", n: "Degradê", d: 30, p: 30 },
  { id: "combo", n: "Corte + barba", d: 60, p: 55 },
  { id: "risco", n: "Freestyle / risco", d: 60, p: 45 },
  { id: "pig", n: "Pigmentação", d: 60, p: 50 },
  { id: "luzes", n: "Luzes", d: 90, p: 90 }
];

const FIRST = 9 * 60; // primeiro horário: 9h
const SLOTS = 23;     // 23 blocos de 30 min: último horário às 20h00 (a barbearia fecha às 20h30)

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const brl = (v) => "R$ " + v.toFixed(2).replace(".", ",");
const hhmm = (i) => {
  const m = FIRST + i * 30;
  return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
};
const ymd = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
const parse = (s) => {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
};
const dlabel = (s, o) => parse(s).toLocaleDateString("pt-BR", o);

const svcOf = (id) => SERVICES.find((x) => x.id === id);
const listOf = (ids) => ids.map(svcOf).filter(Boolean);
const sumD = (l) => l.reduce((a, s) => a + s.d, 0);
const sumP = (l) => l.reduce((a, s) => a + s.p, 0);
const names = (l) => l.map((s) => s.n).join(" + ");
const dur = (m) => (m >= 60 ? Math.floor(m / 60) + "h" + (m % 60 ? String(m % 60).padStart(2, "0") : "") : m + " min");

// Agendamentos ficam salvos só neste navegador (protótipo)
let bookings = [];
try {
  bookings = JSON.parse(localStorage.getItem("lv-bookings") || "[]");
} catch (e) {
  bookings = [];
}
bookings = bookings
  .map((b) => (b.svcs ? b : { ...b, svcs: [b.svc] })) // converte agendamentos antigos (1 serviço)
  .filter((b) => Array.isArray(b.svcs) && b.svcs.length && b.svcs.every(svcOf));
const save = () => {
  try {
    localStorage.setItem("lv-bookings", JSON.stringify(bookings));
  } catch (e) {}
};

const st = { view: "book", svcs: [], date: null, time: null, last: null, err: "", nome: "", tel: "" };

// Próximos 7 dias de funcionamento (terça a sábado)
function openDays() {
  const out = [];
  const d = new Date();
  while (out.length < 7) {
    if (d.getDay() >= 2 && d.getDay() <= 6) out.push(ymd(d));
    d.setDate(d.getDate() + 1);
  }
  return out;
}

// Blocos já ocupados em um dia
function busy(date) {
  const b = new Set();
  bookings
    .filter((x) => x.date === date)
    .forEach((x) => {
      for (let k = 0; k < sumD(listOf(x.svcs)) / 30; k++) b.add(x.start + k);
    });
  return b;
}

// O horário i comporta n blocos seguidos?
function free(date, i, n) {
  if (i + n > SLOTS) return false;
  const b = busy(date);
  for (let k = 0; k < n; k++) if (b.has(i + k)) return false;
  if (date === ymd(new Date())) {
    const now = new Date();
    if (FIRST + i * 30 <= now.getHours() * 60 + now.getMinutes()) return false;
  }
  return true;
}

function render() {
  const app = $("#app");
  $("#toggle").textContent = st.view === "admin" ? "Voltar ao agendamento" : "Área do barbeiro";
  if (st.view === "admin") return renderAdmin(app);
  if (st.view === "done") return renderDone(app);

  const sel = listOf(st.svcs);
  let h =
    '<h2>Serviços</h2><p class="note">Pode escolher mais de um.</p>' +
    SERVICES.map((x) => {
      const on = st.svcs.includes(x.id);
      return `<button type="button" class="card${on ? " on" : ""}" aria-pressed="${on}" data-svc="${x.id}"><span>${on ? "✓ " : ""}${x.n}<small>${dur(x.d)}</small></span><strong>${brl(x.p)}</strong></button>`;
    }).join("");

  if (sel.length) {
    h += `<p class="note"><strong>${names(sel)}</strong><br>${dur(sumD(sel))} · ${brl(sumP(sel))}</p>`;
    h +=
      '<h2>Dia</h2><div class="days">' +
      openDays()
        .map(
          (d) =>
            `<button type="button" class="chip${d === st.date ? " on" : ""}" data-date="${d}"><strong>${dlabel(d, { weekday: "short" })}</strong><br>${dlabel(d, { day: "2-digit", month: "2-digit" })}</button>`
        )
        .join("") +
      "</div>";
  }

  if (sel.length && st.date) {
    const n = sumD(sel) / 30;
    h +=
      '<h2>Horário</h2><div class="slots">' +
      Array.from(
        { length: SLOTS },
        (_, i) =>
          `<button type="button" class="slot${i === st.time ? " on" : ""}" data-time="${i}"${free(st.date, i, n) ? "" : " disabled"}>${hhmm(i)}</button>`
      ).join("") +
      "</div>";
  }

  if (sel.length && st.date && st.time !== null) {
    h += `<h2>Seus dados</h2>
<input id="nome" placeholder="Seu nome" autocomplete="name" value="${esc(st.nome)}">
<input id="tel" placeholder="WhatsApp com DDD" inputmode="tel" autocomplete="tel" value="${esc(st.tel)}">
<p class="err" id="err">${esc(st.err)}</p>
<button type="button" class="btn" id="go">Confirmar ${dlabel(st.date, { weekday: "long" })}, ${hhmm(st.time)}</button>`;
  }
  app.innerHTML = h;
}

function renderDone(app) {
  const b = st.last;
  const sel = listOf(b.svcs);
  const when = dlabel(b.date, { weekday: "long", day: "2-digit", month: "long" }) + ", às " + hhmm(b.start);
  const msg = `Olá! Agendei na LV Barbearia: ${names(sel)}, ${when}. Nome: ${b.name}.`;
  app.innerHTML = `<p class="ok">Horário reservado</p>
<p>${esc(b.name)}, te esperamos na ${esc(when)}.<br>${names(sel)} · ${dur(sumD(sel))} · ${brl(sumP(sel))}</p>
<a class="btn" href="https://wa.me/${ZAP}?text=${encodeURIComponent(msg)}" target="_blank" rel="noopener">Enviar confirmação pelo WhatsApp</a>
<button type="button" class="btn alt" id="again">Novo agendamento</button>`;
}

function renderAdmin(app) {
  const list = [...bookings].sort((a, b) =>
    (a.date + String(a.start).padStart(2, "0")).localeCompare(b.date + String(b.start).padStart(2, "0"))
  );
  let h = "<h2>Agenda</h2>";
  if (!list.length) {
    h += '<p class="note">Nenhum horário marcado ainda. Faça um agendamento na tela do cliente e ele aparece aqui.</p>';
  }
  let cur = "";
  list.forEach((b) => {
    if (b.date !== cur) {
      cur = b.date;
      h += `<h2>${dlabel(b.date, { weekday: "long", day: "2-digit", month: "2-digit" })}</h2>`;
    }
    h += `<div class="card" style="cursor:default"><span><strong>${hhmm(b.start)}</strong> ${names(listOf(b.svcs))}<small>${esc(b.name)} · ${esc(b.phone)}</small></span><button type="button" class="chip" data-del="${b.id}">Cancelar</button></div>`;
  });
  app.innerHTML =
    h + '<p class="note">Protótipo: sem senha e com dados só neste navegador. A versão real terá login e banco de dados.</p>';
}

// Guarda o que a pessoa digitou, para não perder ao trocar de horário
document.addEventListener("input", (e) => {
  if (e.target.id === "nome") st.nome = e.target.value;
  if (e.target.id === "tel") st.tel = e.target.value;
});

document.addEventListener("click", (e) => {
  const t = e.target.closest("button");
  if (!t) return;

  if (t.id === "toggle") {
    st.view = st.view === "admin" ? "book" : "admin";
    return render();
  }
  if (t.dataset.svc) {
    const id = t.dataset.svc;
    st.svcs = st.svcs.includes(id) ? st.svcs.filter((x) => x !== id) : [...st.svcs, id];
    st.time = null; // a duração mudou, então o horário precisa ser escolhido de novo
    st.err = "";
    return render();
  }
  if (t.dataset.date) {
    st.date = t.dataset.date;
    st.time = null;
    return render();
  }
  if (t.dataset.time) {
    st.time = Number(t.dataset.time);
    return render();
  }
  if (t.dataset.del) {
    bookings = bookings.filter((b) => String(b.id) !== t.dataset.del);
    save();
    return render();
  }
  if (t.id === "again") {
    Object.assign(st, { view: "book", svcs: [], date: null, time: null, err: "", nome: "", tel: "" });
    return render();
  }
  if (t.id === "go") {
    const name = $("#nome").value.trim();
    const phone = $("#tel").value.trim();
    if (name.length < 2) {
      $("#err").textContent = "Digite seu nome.";
      return;
    }
    if (phone.replace(/\D/g, "").length < 10) {
      $("#err").textContent = "Digite o WhatsApp com DDD, por exemplo 85 99999-9999.";
      return;
    }
    if (!free(st.date, st.time, sumD(listOf(st.svcs)) / 30)) {
      st.err = "Esse horário acabou de ser ocupado. Escolha outro.";
      st.time = null;
      return render();
    }
    st.last = { id: Date.now(), svcs: [...st.svcs], date: st.date, start: st.time, name, phone };
    bookings.push(st.last);
    save();
    st.view = "done";
    render();
  }
});

render();
