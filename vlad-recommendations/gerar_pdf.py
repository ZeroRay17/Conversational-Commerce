"""Gera PDF com documentacao do sistema de recomendacao Vlad."""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.units import cm, mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable,
)

VLAD_BLUE = HexColor("#05294e")
VLAD_YELLOW = HexColor("#f1c40f")
VLAD_LIGHT = HexColor("#f5f7fa")
GREEN = HexColor("#28a745")
GRAY = HexColor("#6c757d")
WHITE = HexColor("#ffffff")
BLACK = HexColor("#000000")

OUTPUT = "C:/Users/Aluno/Conversational Commerce/vlad-recommendations/Vlad_Recomendacoes_Documentacao.pdf"


def build():
    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=A4,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        leftMargin=2.5 * cm,
        rightMargin=2.5 * cm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    styles.add(ParagraphStyle(
        "CoverTitle", parent=styles["Title"],
        fontSize=28, leading=34, textColor=VLAD_BLUE,
        alignment=TA_CENTER, spaceAfter=10,
    ))
    styles.add(ParagraphStyle(
        "CoverSub", parent=styles["Normal"],
        fontSize=14, leading=18, textColor=GRAY,
        alignment=TA_CENTER, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "H1", parent=styles["Heading1"],
        fontSize=20, leading=24, textColor=VLAD_BLUE,
        spaceBefore=20, spaceAfter=10,
    ))
    styles.add(ParagraphStyle(
        "H2", parent=styles["Heading2"],
        fontSize=15, leading=19, textColor=VLAD_BLUE,
        spaceBefore=14, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "H3", parent=styles["Heading3"],
        fontSize=12, leading=15, textColor=HexColor("#333333"),
        spaceBefore=10, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        "Body", parent=styles["Normal"],
        fontSize=10, leading=14, alignment=TA_JUSTIFY,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "CodeBlock", parent=styles["Normal"],
        fontSize=8.5, leading=11, fontName="Courier",
        backColor=VLAD_LIGHT, spaceAfter=6,
        leftIndent=12, rightIndent=12,
    ))
    styles.add(ParagraphStyle(
        "BulletItem", parent=styles["Normal"],
        fontSize=10, leading=14, leftIndent=20,
        bulletIndent=8, spaceAfter=3,
    ))

    story = []

    # ─── COVER PAGE ──────────────────────────────────────────────
    story.append(Spacer(1, 6 * cm))
    story.append(Paragraph("Vlad Recomendador Inteligente", styles["CoverTitle"]))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="60%", thickness=3, color=VLAD_YELLOW))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Documentacao Tecnica do Sistema de Recomendacao", styles["CoverSub"]))
    story.append(Paragraph("Cold-Start por Demographics + Similaridade Vetorial", styles["CoverSub"]))
    story.append(Spacer(1, 1.5 * cm))
    story.append(Paragraph("Conversational Commerce | Marco 2026", styles["CoverSub"]))
    story.append(PageBreak())

    # ─── OVERVIEW ────────────────────────────────────────────────
    story.append(Paragraph("1. Visao Geral", styles["H1"]))
    story.append(Paragraph(
        "O sistema Vlad Recomendador opera com <b>duas estrategias complementares</b> que cobrem "
        "toda a jornada do usuario, desde a primeira visita (sem historico) ate a navegacao ativa "
        "no catalogo de produtos.",
        styles["Body"],
    ))
    story.append(Paragraph(
        "<b>Estrategia 1 - Cold-Start:</b> Quando o usuario ainda nao clicou em nenhum produto, "
        "o sistema usa dados demograficos (idade, sexo, estado) para gerar um perfil de preferencias "
        "e recomendar produtos relevantes por busca textual com filtros.",
        styles["Body"],
    ))
    story.append(Paragraph(
        "<b>Estrategia 2 - Similar Items:</b> Quando o usuario clica em um produto, o sistema "
        "busca itens semanticamente similares usando busca vetorial (KNN) com embeddings de 384 dimensoes "
        "gerados pelo modelo MiniLM-L12-v2.",
        styles["Body"],
    ))

    # Architecture table
    arch_data = [
        ["Componente", "Arquivo", "Funcao"],
        ["Perfil Demografico", "demographics.py", "Mapeia (idade, sexo, UF) para categorias e faixa de preco"],
        ["Motor de Recomendacao", "recommender.py", "Cold-start (texto+filtro) e Similar Items (vetor KNN)"],
        ["API REST", "app.py", "Endpoints Flask com timing em cada request"],
        ["Frontend", "templates + static", "UI com grid de produtos, modal e painel de tempos"],
    ]
    t = Table(arch_data, colWidths=[3.5 * cm, 3.5 * cm, 9 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(Spacer(1, 8))
    story.append(t)
    story.append(PageBreak())

    # ─── COLD-START ──────────────────────────────────────────────
    story.append(Paragraph("2. Estrategia 1: Cold-Start (Demographics)", styles["H1"]))
    story.append(Paragraph(
        "Usada quando o usuario fornece apenas <b>idade, sexo e estado (UF)</b>. "
        "Sem historico de compras ou cliques previos.",
        styles["Body"],
    ))

    # Step 1
    story.append(Paragraph("2.1 Passo 1 - Construcao do Perfil Demografico", styles["H2"]))
    story.append(Paragraph(
        "Tres tabelas de afinidade sao combinadas para gerar o perfil do usuario:",
        styles["Body"],
    ))

    story.append(Paragraph(
        "<b>Tabela de Afinidade por Sexo (_SEX_AFFINITY):</b> Cada sexo tem uma pontuacao "
        "de 0 a 10 para cada categoria de produto. Exemplo: Masculino tem Video Games = 9, "
        "Makeup = 0. Feminino tem Makeup = 9, Video Games = 0.",
        styles["BulletItem"],
    ))
    story.append(Paragraph(
        "<b>Tabela de Afinidade por Idade (_AGE_AFFINITY):</b> Cada faixa etaria "
        "(0-17, 18-25, 26-35, 36-50, 51+) tem suas pontuacoes. Exemplo: 18-25 tem "
        "Headphones & Earbuds = 9. 36-50 tem Furniture = 8.",
        styles["BulletItem"],
    ))
    story.append(Paragraph(
        "<b>Multiplicador Regional (_REGION_PRICE):</b> Cada UF tem um fator de "
        "poder de compra. SP = 1.3, DF = 1.4, CE = 0.75, AM = 0.8.",
        styles["BulletItem"],
    ))

    story.append(Spacer(1, 6))
    story.append(Paragraph("Formula de Combinacao:", styles["H3"]))
    story.append(Paragraph(
        "Para cada categoria: <font name='Courier'>score = sexo_score * 0.4 + idade_score * 0.6</font>",
        styles["Body"],
    ))
    story.append(Paragraph(
        "Idade pesa 60% porque e mais preditiva de intencao de compra. "
        "As <b>top 8 categorias</b> com maior pontuacao combinada sao selecionadas.",
        styles["Body"],
    ))

    story.append(Spacer(1, 6))
    story.append(Paragraph("Exemplo - Homem, 25 anos, SP:", styles["H3"]))

    ex_data = [
        ["Campo", "Valor"],
        ["Categorias", "Video Games, Headphones & Earbuds, Computers,\nWearable Technology, Computer Monitors, ..."],
        ["Search Query", "Video Games, Headphones & Earbuds, Computers, Wearable Technology"],
        ["Faixa de Preco", "$13.00 - $390.00 (base $10-$300 * SP 1.3)"],
        ["Tempo", "0.05 ms"],
    ]
    t2 = Table(ex_data, colWidths=[3.5 * cm, 12.5 * cm])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t2)

    # Step 2
    story.append(Spacer(1, 10))
    story.append(Paragraph("2.2 Passo 2 - Consulta ao Typesense", styles["H2"]))
    story.append(Paragraph(
        "Com o perfil montado, e feita uma busca textual no Typesense com os seguintes parametros:",
        styles["Body"],
    ))
    story.append(Paragraph(
        'q: "Video Games, Headphones & Earbuds, Computers, Wearable Technology"<br/>'
        'query_by: "title, category_name"<br/>'
        'filter_by: "(category_name:=Video Games || category_name:=Headphones...) '
        '&amp;&amp; effective_price:&lt;=390"<br/>'
        'sort_by: "boughtInLastMonth:desc, stars:desc, reviews:desc"',
        styles["CodeBlock"],
    ))
    story.append(Paragraph(
        "O Typesense ranqueia os documentos pela relevancia do titulo/categoria em relacao "
        "aos termos do perfil, filtrados pelas categorias preferidas e faixa de preco. "
        "Os resultados sao ordenados por <b>popularidade</b> (compras no ultimo mes), "
        "depois estrelas e reviews.",
        styles["Body"],
    ))

    # Step 3 - Fallbacks
    story.append(Paragraph("2.3 Passo 3 - Fallbacks em Cascata", styles["H2"]))
    story.append(Paragraph(
        "Se poucos resultados forem encontrados (menos de 1/3 do k solicitado), "
        "o sistema relaxa progressivamente os filtros:",
        styles["Body"],
    ))

    fb_data = [
        ["Nivel", "Acao", "Quando"],
        ["Fallback 1", "Remove filtro de preco, mantem categorias", "Menos de k/3 resultados"],
        ["Fallback 2", "Troca query para * (wildcard), mantem categorias", "Ainda poucos resultados"],
        ["Fallback 3", "Remove todos os filtros", "Ultimo recurso"],
    ]
    t3 = Table(fb_data, colWidths=[2.5 * cm, 8 * cm, 5.5 * cm])
    t3.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t3)
    story.append(PageBreak())

    # ─── SIMILAR ITEMS ───────────────────────────────────────────
    story.append(Paragraph("3. Estrategia 2: Similar Items (Vector Search)", styles["H1"]))
    story.append(Paragraph(
        "Usada quando o usuario <b>clica em um produto</b>. O sistema busca itens semanticamente "
        "similares usando busca vetorial (nearest-neighbor) com embeddings.",
        styles["Body"],
    ))

    # Pre-processing
    story.append(Paragraph("3.1 Pre-processamento: Geracao dos Embeddings", styles["H2"]))
    story.append(Paragraph(
        "Durante a indexacao dos produtos, o Typesense gera automaticamente um vetor de "
        "<b>384 dimensoes</b> para cada produto usando o modelo <b>ts/all-MiniLM-L12-v2</b> "
        "(Sentence Transformer). O embedding e criado a partir da concatenacao dos campos "
        "<b>title + category_name</b>:",
        styles["Body"],
    ))
    story.append(Paragraph(
        '"Logitech G502 Gaming Mouse" + "Computers"<br/>'
        '&rarr; [0.12, -0.34, 0.08, ..., 0.22]  (384 floats)',
        styles["CodeBlock"],
    ))
    story.append(Paragraph(
        "Esse vetor captura o <b>significado semantico</b> do produto. Produtos com significados "
        "parecidos ficam proximos no espaco vetorial de 384 dimensoes. O indice vetorial usa "
        "o algoritmo <b>HNSW</b> (Hierarchical Navigable Small World) com parametros M=16, "
        "ef_construction=200 e distancia <b>cosseno</b>.",
        styles["Body"],
    ))

    # Step 1
    story.append(Paragraph("3.2 Passo 1 - Buscar o Embedding do Produto Clicado", styles["H2"]))
    story.append(Paragraph(
        "O sistema busca o documento completo no Typesense, incluindo seu vetor de embedding:",
        styles["Body"],
    ))
    story.append(Paragraph(
        'source = typesense.documents["B07W8662SV"].retrieve()<br/>'
        'embedding = source["embedding"]  # lista com 384 floats',
        styles["CodeBlock"],
    ))
    story.append(Paragraph("Tempo medio: <b>~7ms</b>", styles["Body"]))

    # Step 2
    story.append(Paragraph("3.3 Passo 2 - Busca por Vizinhos Mais Proximos (KNN)", styles["H2"]))
    story.append(Paragraph(
        "O vetor de 384 dimensoes e enviado para o Typesense via <b>multi_search</b> (POST), "
        "que suporta payloads grandes sem limite de URL:",
        styles["Body"],
    ))
    story.append(Paragraph(
        'vector_query: "embedding:([0.12, -0.34, ..., 0.22], k:9)"<br/>'
        'filter_by: "id:!=B07W8662SV"  # exclui o proprio item',
        styles["CodeBlock"],
    ))
    story.append(Paragraph(
        "O HNSW encontra os <b>k vizinhos mais proximos</b> por distancia cosseno. "
        "O resultado inclui a distancia de cada item em relacao ao item clicado.",
        styles["Body"],
    ))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Interpretacao das Distancias:", styles["H3"]))

    dist_data = [
        ["Distancia", "Significado", "Exemplo"],
        ["0.00", "Identico", "O proprio item"],
        ["< 0.30", "Muito similar", "Mesmo tipo de produto, variacao"],
        ["0.30 - 0.50", "Relacionado", "Mesma categoria, produto diferente"],
        ["> 0.70", "Pouco relacionado", "Categorias distintas"],
    ]
    t4 = Table(dist_data, colWidths=[3 * cm, 4.5 * cm, 8.5 * cm])
    t4.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t4)

    story.append(Spacer(1, 10))
    story.append(Paragraph("Exemplo Real:", styles["H3"]))

    real_data = [
        ["Produto Fonte", "Produto Recomendado", "Distancia"],
        ["100pcs Mental Health Stickers", "100PCs Star Wars Stickers Pack", "0.2525"],
        ["100pcs Mental Health Stickers", "50 Pcs Cute Bears Stickers for Kids", "0.3109"],
        ["100pcs Mental Health Stickers", "130 Pcs Superhero Stickers for Laptop", "0.3165"],
        ["100pcs Mental Health Stickers", "200 Pcs Purple Ribbon Awareness Bracelets", "0.3393"],
    ]
    t5 = Table(real_data, colWidths=[5 * cm, 7 * cm, 4 * cm])
    t5.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t5)
    story.append(Paragraph(
        "O modelo entendeu que 'stickers' e o conceito central e recomendou outros stickers, "
        "mesmo de categorias diferentes (Baby Gifts, Laptop Accessories, Women's Jewelry).",
        styles["Body"],
    ))
    story.append(PageBreak())

    # ─── FLOW DIAGRAM ───────────────────────────────────────────
    story.append(Paragraph("4. Fluxo Completo do Sistema", styles["H1"]))

    story.append(Paragraph("4.1 Fluxo Cold-Start (Usuario Novo)", styles["H2"]))
    flow1 = [
        ["Etapa", "Entrada", "Processo", "Saida", "Tempo"],
        ["1", "age, sex, region", "demographics.py\nCombina tabelas de afinidade", "Perfil: categorias\n+ faixa de preco", "0.05 ms"],
        ["2", "Perfil", "Typesense text search\n+ filtros categoria/preco", "Resultados ranqueados\npor popularidade", "~34 ms"],
        ["3", "Poucos resultados?", "Fallbacks em cascata\n(relaxa filtros)", "Mais resultados", "~30 ms\ncada"],
        ["-", "-", "TOTAL", "12 produtos", "~94 ms"],
    ]
    t6 = Table(flow1, colWidths=[1.5 * cm, 3.5 * cm, 4 * cm, 4 * cm, 3 * cm])
    t6.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, -1), (-1, -1), HexColor("#d4edda")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, -2), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t6)

    story.append(Spacer(1, 14))
    story.append(Paragraph("4.2 Fluxo Similar Items (Clique em Produto)", styles["H2"]))
    flow2 = [
        ["Etapa", "Entrada", "Processo", "Saida", "Tempo"],
        ["1", "product_id", "Typesense: busca documento\ncompleto com embedding", "Documento + vetor\n[384 floats]", "~7 ms"],
        ["2", "Vetor [384D]", "multi_search POST\nKNN cosine distance", "k vizinhos mais\nproximos com distancia", "~57 ms"],
        ["-", "-", "TOTAL", "8 produtos similares", "~64 ms"],
    ]
    t7 = Table(flow2, colWidths=[1.5 * cm, 3.5 * cm, 4 * cm, 4 * cm, 3 * cm])
    t7.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, -1), (-1, -1), HexColor("#d4edda")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, -2), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t7)
    story.append(PageBreak())

    # ─── TIMING ──────────────────────────────────────────────────
    story.append(Paragraph("5. Benchmark de Performance", styles["H1"]))
    story.append(Paragraph(
        "Todos os tempos sao medidos com <b>time.perf_counter()</b> em milissegundos. "
        "O header HTTP <b>X-Request-Time-Ms</b> e adicionado a cada resposta da API.",
        styles["Body"],
    ))

    timing_data = [
        ["Operacao", "Etapa", "Tempo (ms)"],
        ["Cold-Start", "profile_build_ms", "0.05"],
        ["Cold-Start", "typesense_search_ms", "34.38"],
        ["Cold-Start", "fallback_no_price_ms", "29.60"],
        ["Cold-Start", "fallback_wildcard_ms", "30.10"],
        ["Cold-Start", "total_ms (servidor)", "94.18"],
        ["Cold-Start", "client_roundtrip_ms", "98.20"],
        ["Similar Items", "fetch_source_ms", "6.87"],
        ["Similar Items", "vector_search_ms", "56.63"],
        ["Similar Items", "total_ms (servidor)", "63.52"],
        ["Similar Items", "product_fetch_ms", "14.09"],
        ["Similar Items", "client_roundtrip_ms", "380.10"],
        ["Busca Textual", "search_ms", "~30"],
    ]
    t8 = Table(timing_data, colWidths=[4 * cm, 5 * cm, 4 * cm])
    t8.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("BACKGROUND", (0, 5), (-1, 5), HexColor("#d4edda")),
        ("BACKGROUND", (0, 9), (-1, 9), HexColor("#d4edda")),
        ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
        ("FONTNAME", (0, 9), (-1, 9), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t8)

    story.append(Spacer(1, 14))
    story.append(Paragraph("Observacoes:", styles["H3"]))
    story.append(Paragraph(
        "- A primeira query sempre e mais lenta (cold cache do Typesense). "
        "Queries subsequentes sao significativamente mais rapidas.<br/>"
        "- O client_roundtrip do Similar Items e maior porque o frontend faz "
        "2 requests paralelos (produto + similares).<br/>"
        "- Com a base completa (1.4M produtos vs 4958 atuais), os tempos de "
        "busca vetorial devem aumentar proporcionalmente, mas o HNSW escala "
        "logaritmicamente.",
        styles["Body"],
    ))

    # ─── API ENDPOINTS ───────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(Paragraph("6. Endpoints da API", styles["H1"]))

    api_data = [
        ["Metodo", "Endpoint", "Descricao"],
        ["POST", "/api/recommend/cold-start", 'Body: {"age": 25, "sex": "M", "region": "SP", "k": 12}\nRecomendacoes por perfil demografico'],
        ["GET", "/api/recommend/similar/<id>?k=12", "Itens similares por busca vetorial KNN"],
        ["GET", "/api/products?q=...&page=1&per_page=24", "Busca geral de produtos"],
        ["GET", "/api/product/<id>", "Detalhe de um produto"],
        ["GET", "/api/health", "Health check com contagem de documentos"],
    ]
    t9 = Table(api_data, colWidths=[2 * cm, 6.5 * cm, 7.5 * cm])
    t9.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (0, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t9)

    story.append(Spacer(1, 14))
    story.append(Paragraph("Todas as respostas incluem o campo <b>timings</b> com o tempo "
                           "de cada etapa em milissegundos, alem do header HTTP "
                           "<b>X-Request-Time-Ms</b> com o tempo total do request.", styles["Body"]))

    # ─── TECH STACK ──────────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(Paragraph("7. Stack Tecnologico", styles["H1"]))

    stack_data = [
        ["Tecnologia", "Versao", "Uso"],
        ["Typesense", "30.1", "Search engine + vector index (HNSW)"],
        ["MiniLM-L12-v2", "384D", "Embedding model (auto-embed pelo Typesense)"],
        ["Flask", "3.0+", "API REST com timing middleware"],
        ["Python", "3.11", "Backend"],
        ["Bootstrap", "5.3", "Frontend UI"],
        ["Docker", "-", "Container do Typesense"],
    ]
    t10 = Table(stack_data, colWidths=[4 * cm, 2.5 * cm, 9.5 * cm])
    t10.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VLAD_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 1), (-1, -1), VLAD_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t10)

    # Build
    doc.build(story)
    print(f"PDF gerado: {OUTPUT}")


if __name__ == "__main__":
    build()
