import os, io, json, math, sqlite3, datetime
import pandas as pd
import streamlit as st
from PIL import Image

st.set_page_config(page_title="RemontAI", page_icon="🏠", layout="wide")
st.markdown("""<style>
html { font-size: 106%; }
.stApp, .stApp p, .stApp li, .stApp label, .stApp span { font-family: "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif; }
.stApp p, .stApp li, .stApp label, [data-testid="stMarkdownContainer"] { font-weight: 500; line-height: 1.55; }
h1 { font-size: 2.1rem !important; font-weight: 800 !important; letter-spacing: -0.5px; }
h2, h3 { font-weight: 800 !important; }
[data-testid="stCaptionContainer"] p { font-size: 1rem !important; font-weight: 600 !important; opacity: .8; }
[data-testid="stWidgetLabel"] p { font-size: 1rem !important; font-weight: 700 !important; }
input, textarea, [data-baseweb="select"] div { font-size: 1rem !important; font-weight: 600 !important; }
button[data-baseweb="tab"] p { font-size: 1.05rem !important; font-weight: 700 !important; }
[data-testid="stAlert"] p { font-size: 1rem !important; font-weight: 600 !important; }
.stButton > button, .stDownloadButton > button { font-size: 1rem !important; font-weight: 700 !important; padding: .4rem 1rem; border-radius: 12px; border: 2px solid #0f766e; }
.stButton > button:hover, .stDownloadButton > button:hover { background: #0f766e; color: #fff; border-color: #0f766e; }
[data-testid="stMetric"] { border: 1px solid rgba(128,128,128,.3); border-radius: 14px; padding: 10px 14px; background: rgba(128,128,128,.07); }
[data-testid="stMetricLabel"] p { font-size: 1rem !important; font-weight: 700 !important; }
[data-testid="stMetricValue"] { font-size: 1.6rem !important; font-weight: 800 !important; }
span[data-baseweb="tag"] { background-color: #0f766e !important; }
span[data-baseweb="tag"] span, span[data-baseweb="tag"] svg { color: #fff !important; fill: #fff !important; }
label[data-baseweb="radio"]:has(input:checked) > div:first-child { background-color: #0f766e !important; border-color: #0f766e !important; }
div[data-baseweb="tab-highlight"] { background-color: #0f766e !important; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #0f766e !important; }
[data-baseweb="input"]:focus-within, [data-baseweb="select"]:focus-within > div, [data-baseweb="base-input"]:focus-within { border-color: #0f766e !important; }
.rtable-wrap { overflow-x: auto; margin: .5rem 0 1rem; }
.rtable { width: 100%; border-collapse: collapse; font-size: .95rem; font-weight: 500; }
.rtable th { text-align: left; font-weight: 800; padding: 9px 12px; background: rgba(15,118,110,.14); border-bottom: 2px solid #0f766e; white-space: nowrap; }
.rtable td { padding: 8px 12px; border-bottom: 1px solid rgba(128,128,128,.3); vertical-align: top; }
.rtable td.num { text-align: right; white-space: nowrap; font-weight: 700; }
.rtable tr:hover td { background: rgba(128,128,128,.08); }
.rtable a { font-weight: 700; text-decoration: none; border-bottom: 2px solid #0f766e; }
</style>""", unsafe_allow_html=True)
CAT = pd.read_csv("catalog.csv").fillna("")
_FREE = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3-flash-preview"]
# у каждой модели свой дневной лимит бесплатного уровня: при ошибке 429 переходим к следующей
MODELS = list(dict.fromkeys([os.getenv("GEMINI_MODEL", _FREE[0])] + _FREE))
LANG = {"Русский": "ru", "Қазақша": "kk"}[st.radio("Тіл / Язык", ["Русский", "Қазақша"], horizontal=True, key="lang")]
LANG_NAME = {"ru": "русский", "kk": "казахский"}[LANG]
I18N = {
 "ru": dict(
  caption="От фото комнаты до сметы ремонта · Алматы",
  warn="Цены в демо-каталоге ориентировочные. Смета не заменяет замер и осмотр мастера.",
  tab_new="Новая смета", tab_proj="Мои проекты", photo="Фото комнаты", room="Тип комнаты", style="Стиль",
  L="Длина, м", W="Ширина, м", H="Высота потолка, м", budget="Бюджет на материалы, ₸",
  analyze="🔍 Проанализировать фото", no_key="Не задан GEMINI_API_KEY. Можно выбрать работы вручную ниже.",
  need_key="Нужен GEMINI_API_KEY.", spinner="ИИ анализирует фото...", ai_err="Ошибка ИИ: ",
  saw="Что ИИ увидел на фото", walls="Стены", floor="Пол", ceiling="Потолок", reason="Почему такие работы",
  works_label="Работы (можно убрать лишнее)", in_budget="в бюджете", over_budget="выше бюджета",
  variant="Выбранный вариант", total="Итого: ", explain="💬 Объяснить выбор", proj_name="Название проекта",
  save="💾 Сохранить проект", saved="Проект сохранён во вкладке «Мои проекты»", no_proj="Сохранённых проектов пока нет.",
  open="Открыть ↗", total_caps="ИТОГО", sheet="Смета", pdf_title="Смета ремонта: {room}, {L}x{W} м, вариант «{tier}»",
  pdf_note="Смета ориентировочная и не заменяет замер и осмотр мастера.",
  works={"walls_paint": "Покраска стен", "walls_wallpaper": "Поклейка обоев", "floor_laminate": "Укладка ламината",
         "ceiling_paint": "Покраска потолка", "plinth": "Монтаж плинтуса"},
  tiers={"эконом": "эконом", "оптимум": "оптимум", "премиум": "премиум"},
  rooms={"Гостиная": "Гостиная", "Спальня": "Спальня", "Кухня": "Кухня", "Детская": "Детская", "Коридор": "Коридор"},
  styles={"Современный": "Современный", "Скандинавский": "Скандинавский", "Лофт": "Лофт", "Классика": "Классика", "Минимализм": "Минимализм"},
  cols={}),
 "kk": dict(
  caption="Бөлме суретінен жөндеу сметасына дейін · Алматы",
  warn="Демо-каталогтағы бағалар шамамен. Смета өлшеу мен шебердің тексеруін алмастырмайды.",
  tab_new="Жаңа смета", tab_proj="Менің жобаларым", photo="Бөлме суреті", room="Бөлме түрі", style="Стиль",
  L="Ұзындығы, м", W="Ені, м", H="Төбе биіктігі, м", budget="Материалдарға бюджет, ₸",
  analyze="🔍 Суретті талдау", no_key="GEMINI_API_KEY көрсетілмеген. Жұмыстарды төменнен қолмен таңдауға болады.",
  need_key="GEMINI_API_KEY қажет.", spinner="ЖИ суретті талдап жатыр...", ai_err="ЖИ қатесі: ",
  saw="ЖИ суреттен не көрді", walls="Қабырғалар", floor="Еден", ceiling="Төбе", reason="Неліктен осындай жұмыстар",
  works_label="Жұмыстар (артығын алып тастауға болады)", in_budget="бюджетке сыяды", over_budget="бюджеттен асады",
  variant="Таңдалған нұсқа", total="Барлығы: ", explain="💬 Таңдауды түсіндіру", proj_name="Жоба атауы",
  save="💾 Жобаны сақтау", saved="Жоба «Менің жобаларым» қойындысында сақталды", no_proj="Сақталған жобалар әлі жоқ.",
  open="Ашу ↗", total_caps="БАРЛЫҒЫ", sheet="Смета", pdf_title="Жөндеу сметасы: {room}, {L}x{W} м, «{tier}» нұсқасы",
  pdf_note="Смета шамамен жасалған және өлшеу мен шебердің тексеруін алмастырмайды.",
  works={"walls_paint": "Қабырғаларды бояу", "walls_wallpaper": "Тұсқағаз жапсыру", "floor_laminate": "Ламинат төсеу",
         "ceiling_paint": "Төбені бояу", "plinth": "Плинтус орнату"},
  tiers={"эконом": "үнемді", "оптимум": "оңтайлы", "премиум": "премиум"},
  rooms={"Гостиная": "Қонақ бөлме", "Спальня": "Жатын бөлме", "Кухня": "Асүй", "Детская": "Балалар бөлмесі", "Коридор": "Дәліз"},
  styles={"Современный": "Заманауи", "Скандинавский": "Скандинавиялық", "Лофт": "Лофт", "Классика": "Классика", "Минимализм": "Минимализм"},
  cols={"Работа": "Жұмыс", "Материал": "Материал", "Кол-во": "Саны", "Ед.": "Өлш. бірлігі", "Цена, ₸": "Бағасы, ₸",
        "Сумма, ₸": "Сомасы, ₸", "Магазин": "Дүкен", "Ссылка": "Сілтеме", "Цена проверена": "Баға тексерілген"}),
}
T = I18N[LANG]
WORKS = T["works"]
TIERS = ["эконом", "оптимум", "премиум"]

def get_key():
    try:
        return os.getenv("GEMINI_API_KEY") or st.secrets["GEMINI_API_KEY"]
    except Exception:
        return None

@st.cache_resource
def get_client():
    from google import genai
    from google.genai import types
    return genai.Client(api_key=get_key(), http_options=types.HttpOptions(timeout=30000))  # 30 секунд

def gemini(contents):
    import time
    err = None
    for attempt in range(2):
        busy = False
        for m in MODELS:
            try:
                return get_client().models.generate_content(model=m, contents=contents).text
            except Exception as e:
                err = e
                t = str(e)
                if "429" in t or "RESOURCE_EXHAUSTED" in t:
                    continue  # дневной лимит этой модели исчерпан: сразу пробуем другую
                busy = True  # любая другая ошибка (503, 504, таймаут): один повтор после паузы
        if not busy:
            break
        time.sleep(4)  # перегрузка Google: одна короткая повторная попытка
    raise err

@st.cache_data(show_spinner=False)
def analyze_cached(b, room, style, lang):
    return analyze(Image.open(io.BytesIO(b)).convert("RGB"), room, style, lang)

def analyze(img, room, style, lang):
    p = (f"Ты опытный прораб в Алматы. По фото комнаты ({room}, желаемый стиль: {style}) оцени состояние поверхностей. "
         'Верни ТОЛЬКО JSON: {"walls":"кратко","floor":"кратко","ceiling":"кратко","works":[...],"reason":"1-2 предложения"}. '
         f"Поле works только из списка {list(WORKS)}; выбирай лишь то, что реально нужно по фото. "
         f"Тексты в полях walls, floor, ceiling и reason пиши на языке: {lang}.")
    img = img.copy(); img.thumbnail((800, 800))  # уменьшаем фото: быстрее и дешевле
    t = gemini([p, img]).strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(t)

def calc(L, W, H, works, tier):
    walls, floor, per = 2 * (L + W) * H * 0.9, L * W, 2 * (L + W) - 0.9
    area = {"walls_paint": walls, "walls_wallpaper": walls, "floor_laminate": floor, "ceiling_paint": floor, "plinth": per}
    rows = []
    for w in works:
        for _, r in CAT[(CAT.work == w) & (CAT.tier.isin([tier, "любой"]))].iterrows():
            q = math.ceil(area[w] * r.layers * 1.1 / r.coverage)  # запас 10%
            rows.append({"Работа": WORKS[w], "Материал": r.material, "Кол-во": q, "Ед.": r.unit,
                         "Цена, ₸": int(r.price), "Сумма, ₸": int(q * r.price), "Магазин": r.store,
                         "Ссылка": r.url, "Цена проверена": r.verified})
    return pd.DataFrame(rows, columns=["Работа", "Материал", "Кол-во", "Ед.", "Цена, ₸", "Сумма, ₸", "Магазин", "Ссылка", "Цена проверена"])

def make_xlsx(df):
    b = io.BytesIO()
    out = pd.concat([df, pd.DataFrame([{"Материал": T["total_caps"], "Сумма, ₸": int(df["Сумма, ₸"].sum())}])])
    out = out.rename(columns=T["cols"])
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        out.to_excel(w, index=False, sheet_name=T["sheet"])
        ws = w.sheets[T["sheet"]]
        col = list(out.columns).index(T["cols"].get("Ссылка", "Ссылка")) + 1
        for row in range(2, ws.max_row + 1):
            c = ws.cell(row=row, column=col)
            if isinstance(c.value, str) and c.value.startswith("http"):
                c.hyperlink = c.value
                c.style = "Hyperlink"
        for letter, width in zip("ABCDEFGHI", [18, 55, 9, 18, 10, 12, 18, 40, 16]):
            ws.column_dimensions[letter].width = width
    return b.getvalue()

def make_pdf(df, title):
    from fpdf import FPDF
    font = next((p for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"] if os.path.exists(p)), None)
    if not font:
        return None
    pdf = FPDF(orientation="L"); pdf.add_page(); pdf.add_font("D", fname=font)
    pdf.set_font("D", size=13); pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT"); pdf.set_font("D", size=9)
    cols, ws = ["Работа", "Материал", "Кол-во", "Ед.", "Цена, ₸", "Сумма, ₸"], [45, 95, 20, 35, 28, 32]
    for c, w in zip(cols, ws): pdf.cell(w, 7, T["cols"].get(c, c), border=1)
    pdf.ln()
    for _, r in df.iterrows():
        for c, w in zip(cols, ws): pdf.cell(w, 7, str(r[c])[:55], border=1, link=(r["Ссылка"] if c == "Материал" else ""))
        pdf.ln()
    pdf.set_font("D", size=11); pdf.cell(0, 10, f"{T['total_caps']}: {int(df['Сумма, ₸'].sum()):,} ₸".replace(",", " "), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("D", size=8); pdf.cell(0, 6, T["pdf_note"])
    return bytes(pdf.output())

def db():
    con = sqlite3.connect("projects.db")
    con.execute("create table if not exists p(id integer primary key, ts text, name text, total int, data text)")
    return con

def show_table(df):
    import html
    th = "".join(f"<th>{html.escape(str(T['cols'].get(c, c)))}</th>" for c in df.columns)
    body = ""
    for _, r in df.iterrows():
        tds = ""
        for c in df.columns:
            v = r[c]
            if c == "Ссылка":
                tds += (f'<td><a href="{html.escape(str(v), quote=True)}" target="_blank" rel="noopener">{T["open"]}</a></td>'
                        if isinstance(v, str) and v.startswith("http") else "<td></td>")
            elif c in ("Цена, ₸", "Сумма, ₸"):
                tds += f'<td class="num">{int(v):,}</td>'.replace(",", " ")
            else:
                tds += f"<td>{html.escape(str(v))}</td>"
        body += f"<tr>{tds}</tr>"
    st.markdown(f'<div class="rtable-wrap"><table class="rtable"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>',
                unsafe_allow_html=True)

fmt = lambda v: f"{int(v):,} ₸".replace(",", " ")
st.title("🏠 RemontAI")
st.caption(T["caption"])
st.warning(T["warn"])
tab1, tab2 = st.tabs([T["tab_new"], T["tab_proj"]])

with tab1:
    c1, c2 = st.columns(2)
    with c1:
        up = st.file_uploader(T["photo"], type=["jpg", "jpeg", "png"], key="photo")
        room = st.selectbox(T["room"], list(T["rooms"]), format_func=T["rooms"].get, key="room")
        style = st.selectbox(T["style"], list(T["styles"]), format_func=T["styles"].get, key="style")
    with c2:
        L = st.number_input(T["L"], 1.0, 15.0, 4.5, 0.1, key="L")
        W = st.number_input(T["W"], 1.0, 15.0, 3.5, 0.1, key="W")
        H = st.number_input(T["H"], 2.0, 4.5, 2.7, 0.1, key="H")
        budget = st.number_input(T["budget"], 0, 20_000_000, 600_000, 10_000, key="budget")
        if up:
            img = Image.open(up).convert("RGB"); st.image(img, width="stretch")
    if up and st.button(T["analyze"]):
        if not get_key():
            st.error(T["no_key"])
        else:
            with st.spinner(T["spinner"]):
                try: st.session_state.ai = analyze_cached(up.getvalue(), room, style, LANG_NAME)
                except Exception as e: st.error(f"{T['ai_err']}{e}")
    ai = st.session_state.get("ai")
    if ai:
        st.subheader(T["saw"])
        st.write(f"**{T['walls']}:** {ai.get('walls')}  \n**{T['floor']}:** {ai.get('floor')}  \n"
                 f"**{T['ceiling']}:** {ai.get('ceiling')}  \n**{T['reason']}:** {ai.get('reason')}")
    default = [w for w in (ai or {}).get("works", []) if w in WORKS] or ["walls_paint", "floor_laminate"]
    works = st.multiselect(T["works_label"], list(WORKS), default=default, format_func=WORKS.get)
    if works:
        tot = {t: int(calc(L, W, H, works, t)["Сумма, ₸"].sum()) for t in TIERS}
        for col, (t, v) in zip(st.columns(3), tot.items()):
            col.metric(T["tiers"][t].capitalize(), fmt(v), T["in_budget"] if v <= budget else T["over_budget"],
                       delta_color="normal" if v <= budget else "inverse")
        fit = [i for i, t in enumerate(TIERS) if tot[t] <= budget]
        tier = st.radio(T["variant"], TIERS, index=fit[-1] if fit else 0, horizontal=True, format_func=T["tiers"].get)
        df = calc(L, W, H, works, tier)
        show_table(df)
        st.subheader(f"{T['total']}{fmt(df['Сумма, ₸'].sum())}")
        if st.button(T["explain"]):
            if not get_key(): st.error(T["need_key"])
            else:
                q = (f"Ответь на языке: {LANG_NAME}. Клиент планирует ремонт ({room}, стиль {style}), бюджет {budget} ₸. "
                     f"Суммы по вариантам: {tot}. Выбран вариант «{tier}», работы: {[WORKS[w] for w in works]}. "
                     "Объясни простыми словами за 3-4 предложения, почему этот выбор разумен и на чём можно сэкономить. Не выдумывай цен.")
                try: st.info(gemini(q))
                except Exception as e: st.error(f"{T['ai_err']}{e}")
        d1, d2, d3 = st.columns(3)
        d1.download_button("⬇️ Excel", make_xlsx(df), "smeta.xlsx")
        pdf = make_pdf(df, T["pdf_title"].format(room=T["rooms"][room], L=L, W=W, tier=T["tiers"][tier]))
        if pdf: d2.download_button("⬇️ PDF", pdf, "smeta.pdf")
        name = d3.text_input(T["proj_name"], f"{T['rooms'][room]} {L}x{W}")
        if d3.button(T["save"]):
            con = db(); con.execute("insert into p(ts,name,total,data) values(?,?,?,?)",
                (datetime.datetime.now().strftime("%d.%m.%Y %H:%M"), name, int(df["Сумма, ₸"].sum()), df.to_json(force_ascii=False)))
            con.commit(); st.success(T["saved"])

with tab2:
    rows = db().execute("select id,ts,name,total,data from p order by id desc").fetchall()
    if not rows: st.info(T["no_proj"])
    for i, ts, name, total, data in rows:
        with st.expander(f"{name} · {ts} · {fmt(total)}"):
            show_table(pd.read_json(io.StringIO(data)))
