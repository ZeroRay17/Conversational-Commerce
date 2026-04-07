"""Gera PDF de documentacao do sistema Vlad Recommendations."""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    KeepTogether, HRFlowable,
)

OUTPUT = "documentacao_sistema.pdf"

# ── Styles ───────────────────────────────────────────────────────
styles = getSampleStyleSheet()

s_title = ParagraphStyle(
    "DocTitle", parent=styles["Title"],
    fontSize=16, leading=19, spaceAfter=2*mm,
    textColor=HexColor("#1a1a2e"),
)
s_subtitle = ParagraphStyle(
    "DocSubtitle", parent=styles["Normal"],
    fontSize=9, leading=11, spaceAfter=4*mm,
    textColor=HexColor("#555555"), alignment=TA_CENTER,
)
s_h1 = ParagraphStyle(
    "H1", parent=styles["Heading2"],
    fontSize=11, leading=13, spaceBefore=4*mm, spaceAfter=2*mm,
    textColor=HexColor("#16213e"), borderWidth=0,
)
s_h2 = ParagraphStyle(
    "H2", parent=styles["Heading3"],
    fontSize=9.5, leading=11, spaceBefore=2.5*mm, spaceAfter=1.5*mm,
    textColor=HexColor("#0f3460"),
)
s_body = ParagraphStyle(
    "Body", parent=styles["Normal"],
    fontSize=8, leading=10, spaceAfter=1.5*mm,
    alignment=TA_JUSTIFY,
)
s_code = ParagraphStyle(
    "Code", parent=styles["Code"],
    fontSize=7.5, leading=9, spaceAfter=1*mm,
    fontName="Courier", backColor=HexColor("#f0f0f0"),
    leftIndent=4*mm,
)
s_small = ParagraphStyle(
    "Small", parent=s_body, fontSize=7, leading=8.5, spaceAfter=1*mm,
)
s_bullet = ParagraphStyle(
    "Bullet", parent=s_body, fontSize=7.5, leading=9.5,
    leftIndent=8*mm, bulletIndent=4*mm, spaceAfter=0.8*mm,
)

def bullet(text):
    return Paragraph(f"\u2022 {text}", s_bullet)

def hr():
    return HRFlowable(width="100%", thickness=0.5, color=HexColor("#cccccc"),
                       spaceBefore=1*mm, spaceAfter=1*mm)

# ── Table helper ─────────────────────────────────────────────────
def make_table(headers, rows, col_widths=None):
    data = [headers] + rows
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), HexColor("#16213e")),
        ("TEXTCOLOR",   (0, 0), (-1, 0), white),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, 0), 7),
        ("FONTSIZE",    (0, 1), (-1, -1), 7),
        ("LEADING",     (0, 0), (-1, -1), 9),
        ("ALIGN",       (0, 0), (-1, -1), "LEFT"),
        ("VALIGN",      (0, 0), (-1, -1), "TOP"),
        ("GRID",        (0, 0), (-1, -1), 0.4, HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, HexColor("#f8f8f8")]),
        ("TOPPADDING",  (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING",(0, 0), (-1, -1), 3),
    ]))
    return t


# ── Build document ───────────────────────────────────────────────
doc = SimpleDocTemplate(
    OUTPUT, pagesize=A4,
    topMargin=12*mm, bottomMargin=12*mm,
    leftMargin=14*mm, rightMargin=14*mm,
)
W = A4[0] - 28*mm  # usable width

story = []

# Title
story.append(Paragraph("Vlad Recommendations \u2014 Documentacao Tecnica", s_title))
story.append(Paragraph(
    "Sistema de recomendacao para e-commerce com 70.528 produtos (JSONL) | "
    "3 mecanismos: Cold-Start, Chatbot e Similar Items", s_subtitle))
story.append(hr())

# ═══════════════════════════════════════════════════════════════
# 1. VISAO GERAL
# ═══════════════════════════════════════════════════════════════
story.append(Paragraph("1. Visao Geral da Arquitetura", s_h1))
story.append(Paragraph(
    "O sistema carrega todos os 70.528 produtos de um arquivo JSONL em memoria "
    "(DataStore). Cada produto e normalizado em campos padrao: id, title, effective_price, "
    "stars, reviews, category_name, sub_category, brand, department. "
    "Textos sao normalizados com remocao de acentos (NFKD) para busca accent-insensitive. "
    "Indices em dicionarios (by_id, by_cat, by_subcat, by_brand, by_dept) permitem "
    "acesso O(1). Tokens de titulo sao pre-extraidos para calculo de similaridade.", s_body))

# ═══════════════════════════════════════════════════════════════
# 2. COLD-START
# ═══════════════════════════════════════════════════════════════
story.append(Paragraph("2. Mecanismo 1: Cold-Start (Recomendacao Demografica)", s_h1))

story.append(Paragraph("2.1 Perfil Demografico", s_h2))
story.append(Paragraph(
    "Para usuarios sem historico, o sistema constroi um perfil baseado em <b>idade</b>, "
    "<b>sexo</b> (M/F) e <b>regiao</b> (UF). Cada categoria recebe um score combinado:", s_body))
story.append(Paragraph(
    "<font face='Courier' size='8'>"
    "score(cat) = afinidade_sexo(cat) x 0.4 + afinidade_idade(cat) x 0.6"
    "</font>", s_code))
story.append(Paragraph(
    "As top 8 categorias por score combinado sao selecionadas. "
    "O preco maximo e calculado como: <font face='Courier'>base_max(faixa_etaria) x multiplicador(regiao)</font>.", s_body))

story.append(Paragraph("Afinidades por Sexo (escala 1-10):", s_h2))
story.append(make_table(
    ["Categoria", "Masculino", "Feminino"],
    [
        ["Esportivo / Masculino", "9", "\u2014"],
        ["Feminino", "\u2014", "9"],
        ["Bebidas", "8", "5"],
        ["Camisetas / Camisas", "8 / 7", "5 / \u2014"],
        ["Calcados", "7", "8"],
        ["Acessorios", "6", "8"],
        ["Presente", "5", "8"],
        ["Cozinha / Utilidades", "4 / 4", "7 / 7"],
        ["Roupas", "\u2014", "8"],
        ["Infantil", "4", "6"],
    ],
    col_widths=[W*0.45, W*0.275, W*0.275],
))
story.append(Spacer(1, 2*mm))

story.append(Paragraph("Faixas Etarias e Preco-Base:", s_h2))
story.append(make_table(
    ["Faixa", "Top Categorias", "Preco Min", "Preco Max"],
    [
        ["0-17",   "Infantil(10), Esportivo(8), Camisetas(7), Presente(7)", "R$20", "R$200"],
        ["18-25",  "Esportivo(9), Camisetas(8), Calcados(8), Bebidas(7)", "R$30", "R$400"],
        ["26-35",  "Bebidas(8), Presente(8), Cozinha(7), Esportivo(7)", "R$40", "R$800"],
        ["36-50",  "Presente(9), Bebidas(8), Cozinha(8), Utilidades(8)", "R$50", "R$1000"],
        ["51-120", "Presente(9), Bebidas(8), Cozinha(8), Utilidades(7)", "R$30", "R$600"],
    ],
    col_widths=[W*0.10, W*0.55, W*0.15, W*0.20],
))
story.append(Spacer(1, 2*mm))

story.append(Paragraph("Multiplicadores Regionais (exemplos):", s_h2))
story.append(Paragraph(
    "<font face='Courier' size='7'>"
    "DF=1.4 | SP=1.3 | RJ=1.2 | PR/SC/RS=1.1 | MG/ES=1.0 | BA/PE=0.8 | CE=0.75 | MA/AL=0.7 | PI/AC=0.65"
    "</font>", s_code))

story.append(Paragraph("2.2 Selecao e Filtragem de Produtos", s_h2))
story.append(Paragraph("Para cada categoria do perfil, os produtos passam por 3 filtros:", s_body))
bullet_items = [
    "<b>Filtro de preco:</b> remove produtos acima do price_max regional (mantem categoria se >= 2 produtos restam)",
    "<b>Filtro de sexo:</b> tokens femininos (feminino, mulher, buque, rosas...) excluidos para M; "
    "tokens masculinos (masculino, homem...) excluidos para F; "
    "categorias male-default (Camisetas, Camisas, Masculino) exigem marcador feminino explicito para F",
    "<b>Filtro de idade:</b> para adultos (>= 18), remove produtos com tokens infantis no titulo "
    "(bebe, infantil, menino, menina, newborn, recem, nascido)",
]
for b in bullet_items:
    story.append(bullet(b))

story.append(Paragraph("2.3 Ordenacao e Intercalacao", s_h2))
story.append(Paragraph(
    "Dentro de cada categoria, produtos sao ordenados por: "
    "<b>disponibilidade</b> (desc) > <b>stars</b> (desc) > <b>reviews</b> (desc). "
    "A selecao final usa <b>round-robin</b>: 1 produto de cada categoria por rodada, "
    "garantindo que todas as categorias do perfil aparecam no resultado (k=20).", s_body))

# ═══════════════════════════════════════════════════════════════
# 3. CHATBOT (BUSCA + GPT)
# ═══════════════════════════════════════════════════════════════
story.append(Paragraph("3. Mecanismo 2: Chatbot Conversacional (GPT + Busca)", s_h1))

story.append(Paragraph("3.1 Extracao de Intencao (GPT-4o-mini)", s_h2))
story.append(Paragraph(
    "A mensagem do usuario e enviada ao GPT-4o-mini (temperature=0.1) que extrai um JSON com: "
    "<b>age</b>, <b>sex</b>, <b>region</b>, <b>query</b> (palavras-chave em PT-BR), "
    "<b>price_max</b> e <b>category</b>. "
    "Regras: crianca <= 12 anos forca Brinquedos/Infantil; boneca/lego -> Brinquedos; "
    "vinho/cerveja -> Bebidas; tenis/sapato -> Calcados; perfume -> Perfumaria.", s_body))

story.append(Paragraph("3.2 Motor de Busca (OR com Scoring de Relevancia)", s_h2))
story.append(Paragraph(
    "Cada token da query e buscado no texto normalizado (titulo + categoria + subcategoria + marca + departamento). "
    "A logica e <b>OR</b>: basta 1 token casar. O scoring:", s_body))

story.append(make_table(
    ["Condicao", "Pontos", "Detalhe"],
    [
        ["Palavra exata no titulo (word boundary)", "+10", "re.search(\\\\b tok \\\\b)"],
        ["1a palavra do titulo = token", "+10 extra", "Produto E este item (ex: 'Boneca ...')"],
        ["2a palavra do titulo = token", "+5 extra", "Descritor primario"],
        ["Token parcial no titulo", "+5", "Substring sem word boundary"],
        ["Token na subcategoria", "+7", "Match em sub_category"],
        ["Token na categoria", "+3", "Match em category_name"],
        ["Token em outros campos", "+1", "brand, department"],
        ["Todos os tokens casam (>1)", "+20", "Bonus de match completo"],
        ["Match parcial (>1 token)", "+proporcional", "(matched/total) x 10"],
        ["Produto disponivel", "+1", "is_available = true"],
        ["Avaliacao >= 4 estrelas", "+1", "stars >= 4.0"],
    ],
    col_widths=[W*0.38, W*0.12, W*0.50],
))
story.append(Spacer(1, 2*mm))

story.append(Paragraph(
    "<b>Stopwords</b> (80+): artigos, preposicoes, pronomes e termos genericos "
    "(quero, preciso, algo, produto, coisa, bom, novo...) sao removidos antes da busca. "
    "Pontuacao (!, ?) e acentos sao ignorados.", s_body))

story.append(Paragraph("3.3 Pipeline Completo do Chat", s_h2))
pipl = [
    "<b>1.</b> GPT extrai perfil (age, sex, region, query, price_max, category)",
    "<b>2.</b> Busca com mensagem original (per_page=30)",
    "<b>3.</b> Se GPT query != mensagem, busca adicional com GPT query e merge (sem duplicatas)",
    "<b>4.</b> Se idade <= 12: forca categorias Brinquedos/Infantil/Bebe "
    "(exceto se mensagem contem keywords de calcado/roupa)",
    "<b>5.</b> Fetch por categoria (per_page=30, ou 120 se price_max definido) e merge",
    "<b>6.</b> Filtro de preco: se price_max, mantem apenas produtos dentro do orcamento (minimo 4)",
    "<b>7.</b> Re-ranking: produtos da categoria prioritaria primeiro, depois os demais",
    "<b>8.</b> Top 8 enviados ao GPT para formatacao da resposta consultiva (Vlad Expert)",
]
for p in pipl:
    story.append(bullet(p))

# ═══════════════════════════════════════════════════════════════
# 4. SIMILAR ITEMS
# ═══════════════════════════════════════════════════════════════
story.append(Paragraph("4. Mecanismo 3: Itens Similares (Multi-Signal Scoring)", s_h1))

story.append(Paragraph(
    "Dado um produto-fonte, o sistema busca candidatos nos indices de subcategoria, "
    "categoria, marca e departamento. Cada candidato recebe um score multi-sinal:", s_body))

story.append(make_table(
    ["Sinal", "Peso", "Descricao"],
    [
        ["Mesma subcategoria", "+5", "Sinal mais forte \u2014 produtos do mesmo nicho"],
        ["Mesma marca", "+3", "Afinidade de marca"],
        ["Mesma categoria", "+2", "Mesmo tipo geral de produto"],
        ["Mesmo departamento", "+1", "Agrupamento amplo"],
        ["Overlap de keywords (titulo)", "+1 cada (max 5)", "Tokens compartilhados (sem stopwords, len > 2)"],
        ["Proximidade de preco", "+0 a +1", "min(p1,p2)/max(p1,p2) \u2014 precos iguais = +1"],
    ],
    col_widths=[W*0.28, W*0.14, W*0.58],
))
story.append(Spacer(1, 2*mm))

story.append(Paragraph(
    "Score maximo teorico: 5+3+2+1+5+1 = <b>17 pontos</b>. "
    "Resultados sao ordenados por score decrescente, deduplicados por titulo, "
    "e o produto-fonte e excluido. Retorna top-k (default 8).", s_body))

# ═══════════════════════════════════════════════════════════════
# 5. RESUMO
# ═══════════════════════════════════════════════════════════════
story.append(hr())
story.append(Paragraph("5. Resumo: Comparativo dos 3 Mecanismos", s_h1))

story.append(make_table(
    ["Aspecto", "Cold-Start", "Chatbot", "Similar Items"],
    [
        ["Input", "idade, sexo, regiao", "texto livre (NL)", "product_id"],
        ["IA/ML", "Regras demograficas", "GPT-4o-mini (extracao + resposta)", "Scoring multi-sinal"],
        ["Vetorizacao", "Score = sex*0.4 + age*0.6", "OR-search + position bonus", "subcat+brand+cat+dept+tokens+preco"],
        ["Filtragem", "preco, sexo, idade", "preco, categoria, crianca", "dedup por titulo"],
        ["Ordenacao", "stars/reviews + round-robin", "relevancia (score desc)", "score desc"],
        ["Output", "20 produtos diversificados", "8 produtos + texto GPT", "8 produtos similares"],
    ],
    col_widths=[W*0.14, W*0.28, W*0.30, W*0.28],
))

story.append(Spacer(1, 3*mm))
story.append(Paragraph(
    "<i>Documento gerado automaticamente | Stack: Python, Flask, JSONL in-memory, GPT-4o-mini | "
    "Nenhum banco vetorial externo \u2014 toda a vetorizacao e scoring sao feitos em memoria.</i>", s_small))

# Build
doc.build(story)
print(f"PDF gerado: {OUTPUT}")
