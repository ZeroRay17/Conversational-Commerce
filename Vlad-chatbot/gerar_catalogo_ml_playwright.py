import csv
import time
import random
import re
from urllib.parse import quote_plus
from playwright.sync_api import sync_playwright

SEEDS = {
  "computers_accessories": [
    "notebook", "notebook gamer", "fone bluetooth", "headset bluetooth", "mouse bluetooth", "teclado mecanico",
    "ssd 480gb", "memoria ram 8gb ddr4", "webcam 1080p", "hub usb", "monitor 24 polegadas", "monitor ultrawide",
    "placa de video rtx", "processador i7", "placa-mãe b550", "fonte 750w selo gold", "gabinete mid tower",
    "cooler fan rgb", "water cooler 240mm", "pasta termica prata", "mousepad xxl", "suporte monitor articulado",
    "cabo hdmi 2.1", "cabo displayport", "adaptador wifi usb", "repetidor de sinal", "roteador mesh",
    "hd externo 2tb", "ssd m.2 nvme 1tb", "microfone condensador", "mesa digitalizadora", "placa de captura",
    "leitor de cartao", "caixa de som pc", "filtro de linha", "nobreak 1200va", "limpa telas spray", "joystick pc"
  ],
  "telephony": [
    "smartphone", "celular samsung", "celular motorola", "iphone usado", "carregador turbo type c", "cabo type c",
    "iphone 15 pro", "samsung galaxy s23", "xiaomi redmi note 13", "carregador magsafe", "power bank 20000mah",
    "fone de ouvido lightning", "pelicula de vidro temperado", "capinha anti-impacto", "suporte de mesa celular",
    "gimbal estabilizador", "cartao de memoria 128gb", "adaptador p2 para type-c", "anel de luz para selfie",
    "smart ring", "telefone fixo sem fio", "carregador por inducao", "cabo lightning reforçado", "limpador de entrada de carga",
    "lente macro para celular", "suporte de pescoco para celular", "amplificador de sinal celular", "kit de ferramentas reparo celular"
  ],
  "health_beauty": [
    "escova secadora", "secador de cabelo", "chapinha", "barbeador eletrico", "massageador facial", "escova rotativa",
    "modelador de cachos", "aparador de pelos nariz", "maquina de cortar cabelo", "escova de dentes eletrica",
    "irrigador oral", "espelho com led", "maleta de maquiagem", "kit pinceis profissional", "depilador a laser",
    "balanca bioimpedancia", "massageador de pes", "inalador nebulizador", "termostato digital", "oximetro de pulso",
    "tensor de joelho", "corretor de postura", "kit manicure eletrico", "dermaroller", "limpador de poros a vacuo",
    "esterilizador uv", "termometro infravermelho", "pedicure eletrico", "faixa de cabelo maquiagem", "organizador de cosmeticos"
  ],
  "housewares": [
    "airfryer", "cafeteira", "liquidificador", "panela eletrica", "robo aspirador", "mixer de mao", "sanduicheira",
    "torradeira", "chaleira eletrica", "batedeira planetaria", "processador de alimentos", "mop giratorio",
    "ferro a vapor", "vaporizador de roupas", "balanca de cozinha", "purificador de agua", "maquina de gelo",
    "mini geladeira retro", "jogo de facas inox", "conjunto de panelas ceramica", "moedor de cafe", "espumador de leite",
    "afiador de facas", "jogo de jantar 20 pecas", "organizador de geladeira", "pote hermetico vidro", "fruteira de mesa",
    "escorredor de louca inox", "abridor de vinho eletrico", "assador de frango vertical", "omeleteira eletrica", "crepeira"
  ],
  "sports_leisure": [
    "halter", "tapete yoga", "bola futebol", "kit elasticos mini bands", "kettlebell 8kg", "corda de pular profissional",
    "colchonete academia", "caneleira de peso", "bicicleta ergometrica", "esteira dobravel", "garrafa termica 1l",
    "mochila de hidratacao", "barraca de camping 4 pessoas", "saco de dormir", "lanterna de cabeca", "kit pesca iniciante",
    "prancha de beach tennis", "raquete de ping pong", "patins in line", "skate semi-profissional", "luva de boxe",
    "protetor bucal", "bomba de ar manual", "cronometro esportivo", "oculos de natacao", "touca de silicone",
    "nadadeira", "bola de basquete", "rede de volei", "kit badminton", "bastao de caminhada", "banco de supino"
  ],
  "auto": [
    "carregador veicular", "camera de re", "suporte celular carro", "aspirador de po automotivo", "som bluetooth carro",
    "alto falante 6 polegadas", "kit xenon", "sensor de estacionamento", "rastreador veicular", "aromatizante premium",
    "cera liquida automotiva", "kit polimento", "compressor de ar portatil", "macaco hidraulico", "chave de roda cruz",
    "triangulo de sinalizacao", "extintor abc", "capa de banco couro sintetico", "organizador de porta-malas",
    "multimetro automotivo", "scanner obd2 bluetooth", "lampada led h7", "limpador de parabrisa", "protetor de sol parabrisa",
    "reboque de carga", "suporte de bicicleta para carro", "calha de chuva", "central multimidia android"
  ],
  "garden_tools": [
    "furadeira", "parafusadeira", "jogo de ferramentas", "martelete perfurador", "lixadeira orbital", "serra tico-tico",
    "esmerilhadeira", "trena a laser", "nivel bolha", "soprador termico", "kit brocas aco rapido", "jogo de chaves allen",
    "chave de fenda magnetica", "martelo de unha", "alicate universal", "serrote de poda", "tesoura de jardim",
    "cortador de grama eletrico", "mangueira expansivel", "lavadora de alta pressao", "escada de aluminio articulada",
    "caixa de ferramentas metalica", "soprador de folhas", "roçadeira a gasolina", "pulverizador manual", "pa de bico",
    "ancinho de metal", "trena de fita 50m", "grampeador de tapecaria", "pistola de cola quente profissional"
  ],
  "furniture_decor": [
    "rack sala", "painel tv", "cortina blackout", "puff fofao", "poltrona decorativa", "mesa de centro", "aparador de livros",
    "luminaria de chao", "abajur retro", "papel de parede 3d", "espelho decorativo", "quadro decorativo", "tapete sala",
    "almofadas decorativas", "prateleira suspensa", "nichos de parede", "relogio de parede moderno", "difusor de aromas",
    "cortina de voil", "persiana romana", "vaso de ceramica", "estatua decorativa", "mural de fotos", "vela aromatica",
    "centro de mesa cristal", "porta-retrato de madeira", "cabideiro de parede", "baú decorativo", "manta para sofa"
  ],
  "office_furniture": [
    "cadeira escritorio", "cadeira gamer", "mesa home office", "suporte para notebook", "apoio de pes ergonomico",
    "organizador de documentos", "quadro branco magnetico", "gaveteiro com rodinha", "estante de livros",
    "luminaria de mesa articulada", "suporte cpu com rodas", "biombo divisor de ambiente", "armario de aco",
    "mesa com regulagem de altura", "cadeira ergonomica mesh", "almofada lombar", "protetor de piso para cadeira",
    "caixa organizadora arquivo", "riscadeira de papel", "fragmentadora de papel", "descanso de pulso teclado",
    "porta canetas metalico", "cesto de lixo escritorio", "luminaria de monitor", "painel perfurado pegboard"
  ],
  "watches_gifts": [
    "smartwatch", "relogio masculino", "relogio feminino luxo", "relogio digital esportivo", "pulseira inteligente",
    "colar de prata 925", "anel solitario", "brincos de perola", "carteira de couro", "chaveiro personalizado",
    "caneca termica", "caixa de som retro bluetooth", "porta-retrato digital", "kit vinho abridor eletrico",
    "luminaria projetor galaxia", "fone de ouvido bone conduction", "mini projetor portatil", "agenda executiva",
    "caneta tinteiro", "isqueiro eletrico usb", "baralho plastico profissional", "cubo magico profissional",
    "caixa de som a prova d'agua", "corrente masculina banhada", "relogio de bolso", "kit churrasco presente"
  ]
}

def ml_search_url(query: str) -> str:
    return f"https://lista.mercadolivre.com.br/{quote_plus(query)}"

def parse_brl_price(text: str):
    """
    Aceita:
      - "R$ 1.743,51"
      - "1.743,51"
      - "1743.51" (ex: meta[itemprop=price])
      - "1743"
    """
    t = (text or "").strip()
    t = t.replace("R$", "").strip()

    # Se vier no formato "1743.51" (ponto como decimal) ou "1743"
    if re.fullmatch(r"\d+(\.\d+)?", t):
        try:
            return float(t)
        except:
            return None

    # Formato BR: "1.743,51"
    t = t.replace(".", "").replace(",", ".")
    try:
        return float(t)
    except:
        return None

def main(out_csv="catalogo_produtos.csv", max_por_seed=10, headless=True):
    seen = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            locale="pt-BR",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        with open(out_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["source","item_id","title","category_key","price","permalink","sold_quantity","condition"])

            for cat_key, queries in SEEDS.items():
                for q in queries:
                    url = ml_search_url(q)
                    print(f"[{cat_key}] abrindo: {url}")
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=60000)
                        page.wait_for_timeout(1500)

                        items = page.evaluate("""
() => {
  const cards = Array.from(document.querySelectorAll('li.ui-search-layout__item'));
  const out = [];

  const moneyTextFromContainer = (moneyEl) => {
    if (!moneyEl) return null;

    // Novo layout (andes)
    const frac = moneyEl.querySelector('span.andes-money-amount__fraction');
    const cents = moneyEl.querySelector('span.andes-money-amount__cents');

    if (frac) {
      let txt = (frac.innerText || '').trim();
      if (cents && cents.innerText) txt = txt + ',' + cents.innerText.trim();
      return txt || null;
    }

    // Layout antigo (price-tag)
    const fracOld = moneyEl.querySelector('.price-tag-fraction');
    const centsOld = moneyEl.querySelector('.price-tag-cents');
    if (fracOld) {
      let txt = (fracOld.innerText || '').trim();
      if (centsOld && centsOld.innerText) txt = txt + ',' + centsOld.innerText.trim();
      return txt || null;
    }

    return null;
  };

  for (const c of cards) {
    const a = c.querySelector('a.ui-search-link, a.ui-search-item__group__element, a');
    const titleEl = c.querySelector('h2.ui-search-item__title, h2, h3');
    const href = a?.href || null;
    const title = (titleEl?.innerText || '').trim();

    // 1) Preferência: meta com preço vigente (geralmente promo)
    const metaPrice = c.querySelector('meta[itemprop="price"]')?.getAttribute('content') || null;

    // 2) Fallback: pegar o money-amount NÃO "previous" (não riscado), preferindo a second-line
    let moneyEl =
      c.querySelector('.ui-search-price__second-line span.andes-money-amount:not(.andes-money-amount--previous)') ||
      c.querySelector('span.andes-money-amount:not(.andes-money-amount--previous)') ||
      null;

    // Se ainda assim pegou algo dentro de riscado/del/small, tenta outro candidato
    if (moneyEl && moneyEl.closest('s, del, .ui-search-price__part--small')) {
      const candidates = Array.from(c.querySelectorAll('span.andes-money-amount:not(.andes-money-amount--previous)'))
        .filter(el => !el.closest('s, del, .ui-search-price__part--small'));
      moneyEl = candidates[0] || null;
    }

    const priceTextFromEl = moneyTextFromContainer(moneyEl);

    // Se metaPrice existe, usa ele; senão usa o texto montado
    const priceText = metaPrice || priceTextFromEl;

    if (href && title && priceText) {
      out.push({ href, title, priceText });
    }
  }

  return out;
}
                        """)

                        count = 0
                        for it in items:
                            href = it.get("href")
                            title = it.get("title")
                            priceText = it.get("priceText")

                            if not href or not title:
                                continue
                            if "mercadolivre.com.br" not in href:
                                continue

                            m = re.search(r"(MLB-?\d+|MLB\d+)", href)
                            item_id = m.group(1) if m else href

                            if item_id in seen:
                                continue

                            price = parse_brl_price(priceText)
                            if price is None:
                                continue

                            seen.add(item_id)
                            w.writerow(["mercadolivre", item_id, title, cat_key, price, href, 0, ""])
                            count += 1
                            if count >= max_por_seed:
                                break

                        print(f"  -> coletados {count} itens")
                        time.sleep(1.0 + random.random())

                    except Exception as e:
                        print("ERRO:", e)
                        time.sleep(2.0)

        browser.close()

    print(f"OK! Gerado {out_csv} com {len(seen)} itens únicos.")

if __name__ == "__main__":
    main(headless=True)
