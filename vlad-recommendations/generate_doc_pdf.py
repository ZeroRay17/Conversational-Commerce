"""
Gera um PDF profissional documentando o projeto vlad-recommendations.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor, black, white, grey
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle,
    KeepTogether, ListFlowable, ListItem
)

# ── Cores do projeto ────────────────────────────────────────────────
ORANGE = HexColor("#FF8000")
ORANGE_LIGHT = HexColor("#FFF5E6")
ORANGE_DARK = HexColor("#c05a00")
PURPLE = HexColor("#7c4dff")
DARK = HexColor("#1a1a1a")
GREY = HexColor("#666666")
LIGHT_GREY = HexColor("#f5f5f5")
GREEN = HexColor("#2e7d32")
BORDER = HexColor("#e0e0e0")

# ── Setup ───────────────────────────────────────────────────────────
doc = SimpleDocTemplate(
    "Vlad_Recomendacoes_Documentacao.pdf",
    pagesize=A4,
    leftMargin=2 * cm,
    rightMargin=2 * cm,
    topMargin=2 * cm,
    bottomMargin=2 * cm,
    title="PresenteIA - Documentacao Tecnica",
    author="Vlad Recommendations Team",
)

styles = getSampleStyleSheet()

# ── Estilos customizados ────────────────────────────────────────────
title_style = ParagraphStyle(
    "CustomTitle",
    parent=styles["Title"],
    fontName="Helvetica-Bold",
    fontSize=28,
    textColor=ORANGE,
    spaceAfter=8,
    alignment=TA_CENTER,
)

subtitle_style = ParagraphStyle(
    "CustomSubtitle",
    parent=styles["Normal"],
    fontName="Helvetica",
    fontSize=14,
    textColor=GREY,
    spaceAfter=24,
    alignment=TA_CENTER,
)

h1_style = ParagraphStyle(
    "CustomH1",
    parent=styles["Heading1"],
    fontName="Helvetica-Bold",
    fontSize=20,
    textColor=ORANGE,
    spaceBefore=18,
    spaceAfter=10,
    borderPadding=4,
)

h2_style = ParagraphStyle(
    "CustomH2",
    parent=styles["Heading2"],
    fontName="Helvetica-Bold",
    fontSize=15,
    textColor=DARK,
    spaceBefore=14,
    spaceAfter=8,
)

h3_style = ParagraphStyle(
    "CustomH3",
    parent=styles["Heading3"],
    fontName="Helvetica-Bold",
    fontSize=12,
    textColor=ORANGE_DARK,
    spaceBefore=10,
    spaceAfter=6,
)

body_style = ParagraphStyle(
    "CustomBody",
    parent=styles["Normal"],
    fontName="Helvetica",
    fontSize=10.5,
    textColor=DARK,
    leading=15,
    spaceAfter=8,
    alignment=TA_JUSTIFY,
)

bullet_style = ParagraphStyle(
    "CustomBullet",
    parent=body_style,
    leftIndent=18,
    bulletIndent=6,
    spaceAfter=4,
)

code_style = ParagraphStyle(
    "CustomCode",
    parent=styles["Code"],
    fontName="Courier",
    fontSize=9,
    textColor=DARK,
    backColor=LIGHT_GREY,
    borderColor=BORDER,
    borderWidth=1,
    borderPadding=8,
    leftIndent=10,
    rightIndent=10,
    spaceBefore=6,
    spaceAfter=10,
    leading=12,
)

caption_style = ParagraphStyle(
    "Caption",
    parent=body_style,
    fontSize=9,
    textColor=GREY,
    alignment=TA_CENTER,
    spaceAfter=12,
)

note_style = ParagraphStyle(
    "Note",
    parent=body_style,
    fontSize=9.5,
    textColor=ORANGE_DARK,
    backColor=ORANGE_LIGHT,
    borderColor=ORANGE,
    borderWidth=1,
    borderPadding=8,
    leftIndent=8,
    rightIndent=8,
    spaceBefore=6,
    spaceAfter=10,
)

# ── Helpers ─────────────────────────────────────────────────────────


def hr():
    """Horizontal rule via thin colored table."""
    t = Table([[""]], colWidths=[17 * cm], rowHeights=[2])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), ORANGE)]))
    return t


def make_table(data, col_widths=None, header_color=ORANGE):
    t = Table(data, colWidths=col_widths, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9.5),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, LIGHT_GREY]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
    ]
    t.setStyle(TableStyle(style))
    return t


def bullets(items):
    """Build a bullet list from string items."""
    return ListFlowable(
        [ListItem(Paragraph(it, body_style), leftIndent=14) for it in items],
        bulletType="bullet",
        start="circle",
        bulletColor=ORANGE,
        leftIndent=14,
        spaceBefore=4,
        spaceAfter=8,
    )


# ── Conteudo ────────────────────────────────────────────────────────
story = []

# ═══ CAPA ═══════════════════════════════════════════════════════════
story.append(Spacer(1, 5 * cm))
story.append(Paragraph("PresenteIA", title_style))
story.append(Paragraph(
    "Sistema Inteligente de Recomendacao de Presentes",
    subtitle_style,
))
story.append(Spacer(1, 0.3 * cm))
story.append(hr())
story.append(Spacer(1, 0.8 * cm))
story.append(Paragraph(
    "<b>Vlad Recommendations</b>",
    ParagraphStyle("ProjName", parent=body_style, fontSize=14,
                   alignment=TA_CENTER, textColor=DARK),
))
story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "Documentacao Tecnica do Projeto",
    ParagraphStyle("ProjDesc", parent=body_style, fontSize=11,
                   alignment=TA_CENTER, textColor=GREY),
))
story.append(Spacer(1, 6 * cm))
story.append(Paragraph(
    "Catalogo: 70.528 produtos | 144 categorias | Stack: Python + Flask + OpenAI",
    ParagraphStyle("ProjMeta", parent=body_style, fontSize=9,
                   alignment=TA_CENTER, textColor=GREY),
))
story.append(PageBreak())

# ═══ 1. VISAO GERAL ═════════════════════════════════════════════════
story.append(Paragraph("1. Visao Geral", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "O <b>PresenteIA</b> (vlad-recommendations) e um sistema completo de "
    "recomendacao de produtos focado no mercado brasileiro de e-commerce. "
    "Desenvolvido em Python com Flask, o sistema oferece <b>4 estrategias "
    "distintas</b> de recomendacao, todas baseadas em um catalogo real de "
    "70.528 produtos carregados em memoria para garantir respostas em "
    "tempo real (5 a 50 ms na maioria das chamadas).",
    body_style,
))

story.append(Paragraph(
    "O projeto foi desenhado para ser leve, rapido e pronto para se tornar "
    "uma API publica. Ele combina abordagens classicas (mapeamento por "
    "palavras-chave, scoring de similaridade) com recursos modernos de IA "
    "(GPT-4o-mini para extracao de intencao em linguagem natural).",
    body_style,
))

story.append(Paragraph("Principais Caracteristicas", h3_style))
story.append(bullets([
    "<b>4 estrategias de recomendacao</b>: cold-start, chat IA, similares e presente para amigo",
    "<b>Catalogo em memoria</b>: 70.528 produtos com lookups O(1) por id, categoria, marca e subcategoria",
    "<b>Performance</b>: a maioria dos endpoints responde em menos de 50 ms",
    "<b>Cache LRU</b>: cohort cache (200 entradas) e extract-profile cache (256 entradas)",
    "<b>Toggle de IA</b>: permite ligar/desligar OpenAI no Gift Wizard para comparar precisao vs velocidade",
    "<b>Frontend completo</b>: SPA em vanilla JavaScript, sem dependencias de framework",
    "<b>Pronto para producao</b>: CORS, error handlers, structured logging, validacao de entrada",
]))

# ═══ 2. ARQUITETURA ═════════════════════════════════════════════════
story.append(Paragraph("2. Arquitetura do Sistema", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "O sistema segue uma arquitetura modular baseada em <b>Flask Blueprints</b>. "
    "Cada estrategia de recomendacao vive em seu proprio modulo e pode ser "
    "executada de forma independente (standalone) ou registrada no gateway central.",
    body_style,
))

story.append(Paragraph("Camadas do Sistema", h3_style))

arch_data = [
    ["Camada", "Modulos", "Responsabilidade"],
    ["Gateway", "app.py", "Registra blueprints, CORS, error handlers"],
    ["APIs", "api_cold_start.py\napi_chat.py\napi_similar.py\napi_gift.py",
     "Endpoints REST de cada estrategia"],
    ["Engine", "recommender.py", "Logica de recomendacao + cache LRU"],
    ["Dados", "data_store.py", "Carrega JSONL em memoria com indices"],
    ["IA", "chat.py", "Wrapper OpenAI com cache de extract_profile"],
    ["Demografia", "demographics.py", "Mapeamento (idade, sexo, regiao) -> categorias"],
    ["Config", "config.py\nutils.py",
     "Variaveis de ambiente, normalizacao, helpers"],
]
story.append(make_table(arch_data, col_widths=[2.8 * cm, 4.5 * cm, 8 * cm]))

story.append(Spacer(1, 0.4 * cm))
story.append(Paragraph(
    "<b>Vantagens dessa arquitetura:</b>",
    body_style,
))
story.append(bullets([
    "Cada blueprint pode rodar isolado para deploy em microservicos",
    "DataStore singleton evita reload do JSONL entre requisicoes",
    "Camadas bem definidas facilitam testes unitarios",
    "Configuracao centralizada permite trocar limites sem mexer em codigo",
]))

# ═══ 3. ENDPOINTS DA API ════════════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("3. Endpoints da API", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "O gateway expoe 9 endpoints REST + 5 health checks. Todos retornam JSON "
    "e suportam CORS para integracao com qualquer frontend.",
    body_style,
))

ep_data = [
    ["Metodo", "Endpoint", "Descricao"],
    ["POST", "/api/recommend/cold-start",
     "Recomendacao por demografia (idade/sexo/regiao)"],
    ["POST", "/api/chat",
     "Chat conversacional com GPT extraindo intencao"],
    ["GET", "/api/recommend/similar/<id>",
     "Itens similares a um produto (multi-sinal)"],
    ["POST", "/api/recommend/gift",
     "Presente para amigo por habitos (com toggle IA)"],
    ["GET", "/api/products?q=...",
     "Busca textual com scoring de relevancia"],
    ["GET", "/api/product/<id>", "Detalhes de um produto especifico"],
    ["GET", "/api/categories?top=20",
     "Top categorias com contagem de produtos"],
    ["GET", "/api/products/category/<name>",
     "Produtos de uma categoria, paginados"],
    ["GET", "/api/health", "Status geral + estatisticas"],
]
story.append(make_table(ep_data, col_widths=[1.8 * cm, 5.8 * cm, 7.7 * cm]))

# ═══ 4. ESTRATEGIA 1: COLD-START ════════════════════════════════════
story.append(Paragraph("4. Estrategia 1: Cold-Start", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "<b>Problema:</b> Como recomendar produtos para um usuario novo, sem "
    "historico de compras nem cliques?",
    body_style,
))

story.append(Paragraph(
    "<b>Solucao:</b> Usar dados demograficos basicos (idade, sexo, regiao) "
    "para inferir preferencias atraves de tabelas de afinidade pre-calculadas. "
    "Cada combinacao gera um perfil com top categorias e faixa de preco "
    "ajustada por poder de compra regional.",
    body_style,
))

story.append(Paragraph("Como Funciona", h3_style))
story.append(bullets([
    "<b>Tabela de afinidade por sexo</b>: pesos 0-10 para cada categoria (ex: M -> Esportivo=9, Bebidas=8)",
    "<b>Tabela de afinidade por idade</b>: 5 faixas etarias (0-17, 18-25, 26-35, 36-50, 51+)",
    "<b>Combinacao ponderada</b>: 40% sexo + 60% idade -> top 8 categorias",
    "<b>Multiplicador regional</b>: SP=1.3x, NE=0.7x, DF=1.4x (ajusta faixa de preco)",
    "<b>Round-robin entre categorias</b>: garante diversidade no resultado final",
    "<b>Filtro de genero</b>: remove produtos com marcadores explicitos do sexo oposto",
    "<b>Filtro de idade</b>: remove produtos infantis para usuarios adultos",
]))

story.append(Paragraph(
    "<b>Cache LRU</b>: respostas sao cacheadas por chave "
    "(faixa_idade, sexo, regiao, k) com capacidade de 200 entradas. Cache hits "
    "respondem em menos de 1 ms.",
    note_style,
))

story.append(Paragraph("Exemplo de Requisicao", h3_style))
story.append(Paragraph(
    "<b>POST</b> /api/recommend/cold-start<br/>"
    "<font face='Courier' size='8'>"
    "{ \"age\": 28, \"sex\": \"F\", \"region\": \"SP\", \"k\": 20 }"
    "</font>",
    code_style,
))

# ═══ 5. ESTRATEGIA 2: CHAT IA ═══════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("5. Estrategia 2: Chat Conversacional", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "<b>Problema:</b> Como permitir que o usuario descreva o que quer em "
    "linguagem natural e receba recomendacoes precisas?",
    body_style,
))

story.append(Paragraph(
    "<b>Solucao:</b> Pipeline em 5 etapas combinando GPT-4o-mini com busca "
    "textual em memoria. O GPT extrai a intencao e o catalogo entrega os "
    "produtos.",
    body_style,
))

story.append(Paragraph("Pipeline Completo", h3_style))

pipeline_data = [
    ["Etapa", "Acao", "Tempo Tipico"],
    ["1", "GPT extrai perfil (idade, sexo, regiao, query, categoria)", "300-600 ms"],
    ["2", "Busca textual com mensagem original", "5-15 ms"],
    ["3", "Busca textual com query extraida pelo GPT (se diferente)", "5-15 ms"],
    ["4", "Fetch direto da categoria identificada (top-30)", "1-5 ms"],
    ["5", "Cold-start como fallback (se < 4 produtos)", "5-30 ms"],
    ["6", "Merge + dedup + filtro de orcamento + re-rank", "1-3 ms"],
    ["7", "GPT formata resposta consultiva (opcional)", "400-700 ms"],
]
story.append(make_table(pipeline_data, col_widths=[1.2 * cm, 9.8 * cm, 4.3 * cm]))

story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "<b>Cache de extract_profile</b>: hash MD5 da mensagem normalizada como "
    "chave, capacidade de 256 entradas com eviction LRU. Mensagens repetidas "
    "respondem em 0 ms na fase de extracao.",
    note_style,
))

story.append(Paragraph("Otimizacoes Importantes", h3_style))
story.append(bullets([
    "<b>Categorias dinamicas</b>: o prompt do GPT inclui as categorias REAIS do catalogo (top 25), evitando que o GPT invente nomes",
    "<b>Inferencia infantil</b>: idade <= 12 forca categorias 'Brinquedos', 'Infantil', 'Bebe' (a menos que haja keyword de roupa/calcado)",
    "<b>Re-rank por categoria</b>: produtos da categoria detectada pelo GPT vao para o topo",
    "<b>Historico conversacional</b>: ultimas 6 mensagens enviadas como contexto na resposta",
    "<b>Filtro de orcamento</b>: aplicado apos merge, mantendo minimo de 4 produtos",
]))

# ═══ 6. ESTRATEGIA 3: SIMILARES ═════════════════════════════════════
story.append(Paragraph("6. Estrategia 3: Itens Similares", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "<b>Problema:</b> Quando o usuario clica em um produto, mostrar outros "
    "que ele tambem possa gostar.",
    body_style,
))

story.append(Paragraph(
    "<b>Solucao:</b> Algoritmo de scoring multi-sinal com sistema de "
    "diversificacao MMR (Maximal Marginal Relevance).",
    body_style,
))

story.append(Paragraph("Sinais e Pesos", h3_style))

sim_data = [
    ["Sinal", "Peso", "Justificativa"],
    ["Mesma sub-categoria", "+5", "Indicador mais forte de similaridade"],
    ["Mesma marca", "+3", "Usuarios fieis a marcas"],
    ["Mesma categoria", "+2", "Categoria como reforco"],
    ["Mesmo departamento", "+1", "Hierarquia mais ampla"],
    ["Palavra-chave do titulo", "+1 (max 5)", "Captura similaridade textual"],
    ["Faixa de preco similar", "+0..1", "Relevante para budget"],
]
story.append(make_table(sim_data, col_widths=[5.5 * cm, 3 * cm, 8 * cm]))

story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "<b>MMR para diversidade:</b> apos o scoring inicial, aplicamos uma "
    "penalidade nos itens que compartilham a mesma sub-categoria com itens "
    "ja selecionados. Lambda = 0.7 (70% relevancia, 30% diversidade). "
    "Isso evita que todas as recomendacoes sejam variantes do mesmo modelo.",
    body_style,
))

story.append(Paragraph(
    "<b>Performance:</b> O candidate pool e capado em 300 produtos para "
    "manter o scoring em O(1). Tempo tipico: 1 a 3 ms.",
    note_style,
))

# ═══ 7. ESTRATEGIA 4: PRESENTE PARA AMIGO ═══════════════════════════
story.append(PageBreak())
story.append(Paragraph("7. Estrategia 4: Presente para Amigo", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "<b>Problema:</b> O usuario quer comprar um presente para um amigo mas "
    "nao sabe o que. Ele descreve 3 habitos do amigo em linguagem livre.",
    body_style,
))

story.append(Paragraph(
    "<b>Solucao:</b> Sistema dual com toggle entre dois modos de extracao: "
    "<b>Keywords</b> (mapeamento O(1), gratis, instantaneo) e <b>IA</b> "
    "(GPT-4o-mini, semantica, mais preciso).",
    body_style,
))

story.append(Paragraph("Modo Keywords (Default)", h3_style))
story.append(Paragraph(
    "Usa um dicionario hard-coded de ~70 palavras-chave em portugues mapeadas "
    "para categorias do catalogo. Tokeniza cada habito, remove stopwords e "
    "busca matches exatos.",
    body_style,
))
story.append(bullets([
    "<b>Velocidade</b>: ~0.05 ms por habito",
    "<b>Custo</b>: zero (sem chamada externa)",
    "<b>Cobertura</b>: ~70 palavras-chave em 14 categorias semanticas",
    "<b>Limitacao</b>: falha em frases que nao contem palavras exatas do dicionario",
]))

story.append(Paragraph("Modo IA (Toggle)", h3_style))
story.append(Paragraph(
    "Quando o toggle e ativado, os 3 habitos sao enviados ao GPT-4o-mini junto "
    "com a lista REAL de categorias do catalogo. O GPT retorna 2-4 categorias "
    "validas + um label personalizado para cada habito.",
    body_style,
))
story.append(bullets([
    "<b>Velocidade</b>: ~3.000 a 15.000 ms (depende da latencia OpenAI)",
    "<b>Custo</b>: ~1 chamada GPT por requisicao",
    "<b>Cobertura</b>: ilimitada (entende qualquer frase em portugues)",
    "<b>Fallback automatico</b>: se a IA falhar (sem API key, timeout), volta para keywords",
]))

story.append(Paragraph("Comparacao Pratica", h3_style))

cmp_data = [
    ["Frase do usuario", "Keywords", "IA"],
    ["adora cozinhar receitas italianas", "OK (3 cats)", "OK (3 cats)"],
    ["adora ficar bonita e se cuidar", "FALHA (0 cats)", "OK (Perfumaria, Corpo)"],
    ["faz exercicio fisico todo dia", "FALHA (0 cats)", "OK (Esportivo, Calcados)"],
    ["curte um som pesado e vai em show", "FALHA (0 cats)", "OK (Audio, Acessorios)"],
    ["coleciona coisas nerds e cultura pop", "FALHA (0 cats)", "OK (Brinquedos, Presente)"],
]
story.append(make_table(cmp_data, col_widths=[7 * cm, 4 * cm, 5.5 * cm]))

story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "<b>Conclusao:</b> Use Keywords para frases diretas com palavras-chave "
    "obvias (rapido e gratis). Use IA quando o usuario descreve habitos de "
    "forma indireta ou metaforica (mais preciso, porem mais lento e com custo).",
    note_style,
))

story.append(Paragraph("Algoritmo de Scoring", h3_style))
story.append(bullets([
    "Para cada categoria extraida, pega top-20 produtos por rating",
    "Cada produto recebe score de posicao (20 - rank)",
    "Bonus de +8 por habito adicional que matche o produto",
    "Bonus de +2 se disponivel em estoque",
    "Bonus de +1 se rating >= 4.0 estrelas",
    "<b>Round-robin entre categorias</b> para garantir diversidade no resultado final",
    "Limite atual: 24 produtos retornados",
]))

# ═══ 8. DATASTORE ═══════════════════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("8. DataStore - O Coracao do Sistema", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "Todo o desempenho do sistema vem do <b>DataStore</b>: uma classe Python "
    "que carrega o catalogo JSONL inteiro em memoria na inicializacao e "
    "constroi indices para lookups O(1).",
    body_style,
))

story.append(Paragraph("O Que Acontece na Inicializacao", h3_style))
story.append(bullets([
    "Le o arquivo crm-products.jsonl (~280 MB) linha por linha",
    "Tenta UTF-8, fallback para Latin-1 em caso de erro",
    "Normaliza cada produto para um formato unificado (22 campos)",
    "Constroi 5 indices: by_id, by_cat, by_subcat, by_brand, by_dept",
    "Pre-computa tokens do titulo e texto de busca normalizado para cada produto",
    "Conta produtos pulados (linhas malformadas) para logging",
]))

story.append(Paragraph(
    "<b>Tempo de carga tipico:</b> 4 a 6 segundos para 70.528 produtos. "
    "Memoria utilizada: aproximadamente 500 MB. Ha 144 categorias, 394 "
    "subcategorias e 1.549 marcas distintas.",
    note_style,
))

story.append(Paragraph("Metodos Principais", h3_style))

ds_data = [
    ["Metodo", "Descricao", "Complexidade"],
    ["get_by_id(pid)", "Busca produto por ID", "O(1)"],
    ["get_by_category(cat)", "Lista produtos de uma categoria", "O(1) lookup + slice"],
    ["search(q)", "Busca textual com scoring de relevancia", "O(n) com early exit"],
    ["get_similar(pid)", "Itens similares com MMR", "O(300) capped"],
    ["get_by_categories(cats)", "Round-robin multi-categoria com filtros", "O(k * n)"],
    ["categories_with_counts()", "Top categorias por volume", "O(k log k)"],
]
story.append(make_table(ds_data, col_widths=[5 * cm, 7.5 * cm, 4 * cm]))

# ═══ 9. STACK TECNOLOGICO ═══════════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("9. Stack Tecnologico", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

stack_data = [
    ["Camada", "Tecnologia", "Versao", "Uso"],
    ["Backend", "Python", "3.11+", "Linguagem principal"],
    ["Web Framework", "Flask", "3.0+", "Roteamento e blueprints"],
    ["CORS", "flask-cors", "4.0+", "Cross-origin para frontend"],
    ["IA", "OpenAI", "1.0+", "GPT-4o-mini para extracao"],
    ["Config", "python-dotenv", "1.0+", "Variaveis de ambiente"],
    ["Producao", "gunicorn", "22.0+", "WSGI server"],
    ["Frontend", "Vanilla JS", "ES6+", "Sem framework, 0 dependencias build"],
    ["UI Kit", "Bootstrap", "5.3", "Layout e modais"],
    ["Markdown", "marked.js", "latest", "Renderizacao chat"],
    ["Fontes", "Montserrat", "Google", "Tipografia"],
]
story.append(make_table(stack_data, col_widths=[3 * cm, 4 * cm, 2.5 * cm, 7 * cm]))

# ═══ 10. PERFORMANCE ════════════════════════════════════════════════
story.append(Spacer(1, 0.5 * cm))
story.append(Paragraph("10. Performance Benchmarks", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "Medicoes feitas em hardware de desenvolvimento (Windows 10, Python 3.11). "
    "Todos os tempos sao server-side, excluindo network roundtrip.",
    body_style,
))

perf_data = [
    ["Endpoint", "Cache HIT", "Cache MISS"],
    ["/api/health", "< 1 ms", "< 1 ms"],
    ["/api/categories", "< 1 ms", "< 1 ms"],
    ["/api/recommend/cold-start", "< 1 ms", "20-40 ms"],
    ["/api/recommend/similar/<id>", "N/A", "1-3 ms"],
    ["/api/products?q=...", "N/A", "10-30 ms"],
    ["/api/recommend/gift (Keywords)", "N/A", "5-15 ms"],
    ["/api/recommend/gift (IA)", "N/A", "3.000-15.000 ms"],
    ["/api/chat (sem format)", "N/A", "300-700 ms"],
    ["/api/chat (com format)", "N/A", "800-2.000 ms"],
]
story.append(make_table(perf_data, col_widths=[7 * cm, 4 * cm, 5.5 * cm]))

story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "<b>Insights de Performance:</b>",
    body_style,
))
story.append(bullets([
    "Endpoints sem IA respondem em <b>menos de 50 ms</b> na maioria dos casos",
    "Cache LRU do cold-start reduz tempo de 30 ms para menos de 1 ms",
    "Search textual e o gargalo dos endpoints sem IA (varredura O(n))",
    "Endpoints com GPT sao dominados pela latencia da OpenAI (300-700 ms por chamada)",
    "Modo IA do gift e ~300.000x mais lento que keywords, mas resolve casos onde keywords falham 100%",
]))

# ═══ 11. SEGURANCA ══════════════════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("11. Seguranca e Validacao", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph(
    "O projeto implementa validacao de entrada e tratamento de erros em "
    "todos os endpoints, seguindo praticas de seguranca para APIs publicas.",
    body_style,
))

story.append(Paragraph("Medidas Implementadas", h3_style))
story.append(bullets([
    "<b>Validacao de tipos</b>: idade entre 0-120, sexo em {M, F}, regiao em UFs validas",
    "<b>Bounds checking</b>: k limitado a 40, per_page a 60, message a 2000 chars",
    "<b>Sanitizacao</b>: todas as queries normalizadas (strip accents, lowercase)",
    "<b>Error handlers globais</b>: 400, 404, 405, 500 retornam JSON consistente",
    "<b>Logging seguro</b>: stack traces vao para o log, nunca para o cliente",
    "<b>API key isolada</b>: OPENAI_API_KEY apenas em .env (nao versionado)",
    "<b>Lazy initialization</b>: cliente OpenAI so e criado na primeira chamada",
    "<b>Fallback gracioso</b>: se OpenAI falhar, sistema continua funcionando com keywords",
    "<b>CORS configurado</b>: apenas /api/* permite cross-origin",
]))

# ═══ 12. ESTRUTURA DE ARQUIVOS ══════════════════════════════════════
story.append(Paragraph("12. Estrutura de Arquivos", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

files_data = [
    ["Arquivo", "Linhas", "Funcao"],
    ["app.py", "~130", "Gateway Flask, registra blueprints, error handlers"],
    ["data_store.py", "~470", "Carrega JSONL, indices, busca, similares"],
    ["recommender.py", "~130", "Cold-start com cache LRU"],
    ["demographics.py", "~115", "Tabelas de afinidade idade/sexo/regiao"],
    ["chat.py", "~205", "Wrapper OpenAI, cache extract_profile"],
    ["api_cold_start.py", "~95", "Blueprint cold-start + validacao"],
    ["api_chat.py", "~200", "Blueprint chat + pipeline 5 etapas"],
    ["api_similar.py", "~130", "Blueprint similares + busca + categorias"],
    ["api_gift.py", "~480", "Blueprint gift + toggle IA + scoring"],
    ["config.py", "~55", "Configuracao centralizada"],
    ["utils.py", "~70", "Helpers compartilhados"],
    ["templates/index.html", "~280", "SPA frontend"],
    ["static/app.js", "~700", "Logica do frontend"],
    ["static/styles.css", "~1.000", "Design system PresenteIA"],
]
story.append(make_table(files_data, col_widths=[5 * cm, 1.8 * cm, 9.7 * cm]))

# ═══ 13. COMO RODAR ═════════════════════════════════════════════════
story.append(PageBreak())
story.append(Paragraph("13. Como Rodar o Projeto", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph("1. Instalar Dependencias", h3_style))
story.append(Paragraph(
    "<font face='Courier' size='9'>"
    "python -m venv .venv<br/>"
    ".venv\\Scripts\\activate<br/>"
    "pip install -r requirements.txt"
    "</font>",
    code_style,
))

story.append(Paragraph("2. Configurar .env", h3_style))
story.append(Paragraph(
    "<font face='Courier' size='9'>"
    "OPENAI_API_KEY=sk-...<br/>"
    "FLASK_PORT=5001<br/>"
    "OPENAI_MODEL=gpt-4o-mini<br/>"
    "LOG_LEVEL=INFO"
    "</font>",
    code_style,
))

story.append(Paragraph("3. Rodar em Desenvolvimento", h3_style))
story.append(Paragraph(
    "<font face='Courier' size='9'>"
    "python app.py"
    "</font>",
    code_style,
))
story.append(Paragraph(
    "Acesse <b>http://127.0.0.1:5001</b> no navegador.",
    body_style,
))

story.append(Paragraph("4. Rodar em Producao (Gunicorn)", h3_style))
story.append(Paragraph(
    "<font face='Courier' size='9'>"
    "gunicorn app:app -w 4 -b 0.0.0.0:5001 --timeout 60"
    "</font>",
    code_style,
))

story.append(Paragraph("5. Testar API", h3_style))
story.append(Paragraph(
    "<font face='Courier' size='9'>"
    "curl -X POST http://localhost:5001/api/recommend/gift \\<br/>"
    "&nbsp;&nbsp;-H \"Content-Type: application/json\" \\<br/>"
    "&nbsp;&nbsp;-d '{\"habits\":[\"cozinhar\",\"correr\",\"musica\"],\"use_ai\":false}'"
    "</font>",
    code_style,
))

# ═══ 14. ROADMAP ════════════════════════════════════════════════════
story.append(Paragraph("14. Proximos Passos / Roadmap", h1_style))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))

story.append(Paragraph("Curto Prazo", h3_style))
story.append(bullets([
    "Adicionar testes unitarios (pytest) para todos os blueprints",
    "Implementar rate limiting (flask-limiter) para endpoints de IA",
    "Adicionar metricas de uso (Prometheus exporter)",
    "Documentacao OpenAPI/Swagger para os endpoints",
]))

story.append(Paragraph("Medio Prazo", h3_style))
story.append(bullets([
    "Migrar DataStore para SQLite ou DuckDB para reduzir uso de memoria",
    "Implementar busca vetorial com sentence-transformers",
    "Adicionar A/B testing entre estrategias de recomendacao",
    "Cache distribuido (Redis) para multi-instance",
]))

story.append(Paragraph("Longo Prazo", h3_style))
story.append(bullets([
    "Treinar modelo de recomendacao com dados de cliques reais",
    "Personalizacao por usuario logado (collaborative filtering)",
    "Suporte multi-idioma (es, en) alem de portugues",
    "Deploy serverless (AWS Lambda + DynamoDB)",
]))

# ═══ RODAPE ═════════════════════════════════════════════════════════
story.append(Spacer(1, 1 * cm))
story.append(hr())
story.append(Spacer(1, 0.3 * cm))
story.append(Paragraph(
    "<i>Documentacao gerada automaticamente | PresenteIA - Vlad Recommendations</i>",
    caption_style,
))

# ── Build ───────────────────────────────────────────────────────────
doc.build(story)
print("PDF gerado: Vlad_Recomendacoes_Documentacao.pdf")
