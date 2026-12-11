// Número da barbearia no formato 55DDDNÚMERO (ex.: 5585999999999). Vazio = o cliente escolhe o contato.
const ZAP = "";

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
const SLOTS = 23;     // 23 blocos de 30 min: último horário às 20h00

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

// Agendamentos ficam salvos só neste navegador (protótipo)
let bookings = [];
try {
  bookings = JSON.parse(localStorage.getItem("lv-bookings") || "[]");
} catch (e) {
  bookings = [];
}
bookings = bookings.filter((b) => svcOf(b.svc)); // descarta agendamentos de serviços que não existem mais
const save = () => {
  try {
    localStorage.setItem("lv-bookings", JSON.stringify(bookings));
  } catch (e) {}
};

const st = { view: "book", svc: null, date: null, time: null, last: null, err: "", nome: "", tel: "" };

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
      for (let k = 0; k < svcOf(x.svc).d / 30; k++) b.add(x.start + k);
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

  const s = svcOf(st.svc);
  let h =
    "<h2>Serviço</h2>" +
    SERVICES.map(
      (x) =>
        `<button type="button" class="card${x.id === st.svc ? " on" : ""}" data-svc="${x.id}"><span>${x.n}<small>${x.d} min</small></span><strong>${brl(x.p)}</strong></button>`
    ).join("");

  if (s) {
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

  if (s && st.date) {
    const n = s.d / 30;
    h +=
      '<h2>Horário</h2><div class="slots">' +
      Array.from(
        { length: SLOTS },
        (_, i) =>
          `<button type="button" class="slot${i === st.time ? " on" : ""}" data-time="${i}"${free(st.date, i, n) ? "" : " disabled"}>${hhmm(i)}</button>`
      ).join("") +
      "</div>";
  }

  if (s && st.date && st.time !== null) {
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
  const s = svcOf(b.svc);
  const when = dlabel(b.date, { weekday: "long", day: "2-digit", month: "long" }) + ", às " + hhmm(b.start);
  const msg = `Olá! Agendei na LV Barbearia: ${s.n}, ${when}. Nome: ${b.name}.`;
  app.innerHTML = `<p class="ok">Horário reservado</p>
<p>${esc(b.name)}, te esperamos na ${esc(when)}.<br>${s.n} · ${brl(s.p)}</p>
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
    h += `<div class="card" style="cursor:default"><span><strong>${hhmm(b.start)}</strong> ${svcOf(b.svc).n}<small>${esc(b.name)} · ${esc(b.phone)}</small></span><button type="button" class="chip" data-del="${b.id}">Cancelar</button></div>`;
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
    st.svc = t.dataset.svc;
    st.time = null;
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
    Object.assign(st, { view: "book", svc: null, date: null, time: null, err: "", nome: "", tel: "" });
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
    if (!free(st.date, st.time, svcOf(st.svc).d / 30)) {
      st.err = "Esse horário acabou de ser ocupado. Escolha outro.";
      st.time = null;
      return render();
    }
    st.last = { id: Date.now(), svc: st.svc, date: st.date, start: st.time, name, phone };
    bookings.push(st.last);
    save();
    st.view = "done";
    render();
  }
});

render();
