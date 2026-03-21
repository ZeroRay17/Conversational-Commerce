import os
import json
import pickle
import pandas as pd
import numpy as np
from datetime import datetime
from openai import OpenAI

# Inicializa o cliente OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --- CARREGAMENTO DO SISTEMA (MODELO DE 8 VARIÁVEIS) ---
try:
    MODEL_PATH = os.path.join(os.path.dirname(__file__), 'data', 'modelo_expert.pkl')
    with open(MODEL_PATH, 'rb') as f:
        ml_package = pickle.load(f)
    
    ml_model = ml_package['modelo']
    le_state = ml_package['le_state']
    le_cat   = ml_package['le_cat']
    features_cols = ml_package['features']
    medias_treino = ml_package['medias'] 
    
    print(f"✅ DEBUG: Sistema carregado com as 8 features: {features_cols}")
except Exception as e:
    print(f"❌ DEBUG: Erro no carregamento: {e}")
    ml_model = None

def get_ml_prediction(uf, price, installments, weight_g=None, volume_cm3=None, desc_len=None):
    print("\n" + "*"*20 + " FASE 2: PREDIÇÃO ML (FILTRO COMPLETO) " + "*"*20)
    try:
        # 1. Encoding do Estado
        uf_upper = uf.upper() if uf else 'SP'
        est_cod = int(le_state.transform([uf_upper])[0]) if uf_upper in le_state.classes_ else int(le_state.transform(['SP'])[0])

        # 2. Tratamento de Variáveis Físicas (Peso e Volume)
        # Se o usuário não informar, usamos a média da base Olist
        peso = float(weight_g) if weight_g else medias_treino['product_weight_g']
        volume = float(volume_cm3) if volume_cm3 else medias_treino['product_volume_cm3']
        descricao = float(desc_len) if desc_len else medias_treino['product_description_lenght']
        
        # Cálculo da Densidade (A "Mágica")
        densidade = peso / (volume + 1)

        # 3. Construção do Vetor de Entrada (8D)
        dados_input = {
            'customer_state_enc': est_cod,
            'price': float(price),
            'freight_value': float(price * 0.15) if peso < 5000 else float(price * 0.25), # Frete maior para itens pesados
            'product_weight_g': peso,
            'payment_installments': int(installments or 1),
            'product_volume_cm3': volume,
            'product_density': densidade,
            'product_description_lenght': descricao
        }

        print(f"📊 DEBUG: Vetor de Decisão: {json.dumps(dados_input, indent=2)}")

        input_df = pd.DataFrame([dados_input])[features_cols]
        probs = ml_model.predict_proba(input_df)[0]
        ranking = sorted(zip(le_cat.classes_, probs), key=lambda x: x[1], reverse=True)
        
        return ranking[:3]
    except Exception as e:
        print(f"❌ DEBUG: Erro no cálculo: {e}")
        return []

def chat(user_text):
    print("\n" + "!"*20 + " FASE 1: EXTRAÇÃO MULTI-FEATURE " + "!"*20)
    
    # Extração Ampliada: Agora o GPT busca peso, dimensões e detalhes técnicos
    extraction_prompt = (
        "Você é um extrator de dados de e-commerce. Extraia as seguintes chaves em JSON:\n"
        "- uf (sigla do estado)\n"
        "- price (apenas número)\n"
        "- installments (número de parcelas)\n"
        "- weight_g (converta kg para gramas se necessário)\n"
        "- volume_cm3 (se ele der dimensões como 10x10x10, calcule o volume)\n"
        "- desc_len (se ele quiser algo 'muito detalhado' use 1000, se for 'simples' use 200)\n"
        "Se não encontrar a informação, use null."
    )
    
    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": extraction_prompt},
            {"role": "user", "content": user_text}
        ],
        response_format={"type": "json_object"}
    )
    
    entities = json.loads(res.choices[0].message.content)
    print(f"📦 DEBUG: Entidades Filtradas: {entities}")

    # Processamento ML
    ml_context = ""
    if entities.get('uf') and entities.get('price'):
        recs = get_ml_prediction(
            uf=entities['uf'], 
            price=entities['price'], 
            installments=entities.get('installments'),
            weight_g=entities.get('weight_g'),
            volume_cm3=entities.get('volume_cm3'),
            desc_len=entities.get('desc_len')
        )
        
        # Tradução amigável dos dados físicos para o GPT usar na justificativa
        peso_info = f"{entities.get('weight_g')}g" if entities.get('weight_g') else "Peso médio padrão"
        ml_context = f"DADOS OLIST: {recs}. Filtro aplicado: Peso de {peso_info}."

    # Síntese da Resposta Consultiva (Prompt com aspas triplas para evitar conflitos)
    print("\n" + "!"*20 + " FASE 3: RESPOSTA CONSULTIVA " + "!"*20)
    system_prompt = f'''
Você é o 'Vlad Expert', um Consultor de Vendas Sênior especializado no ecossistema Olist. Sua missão é converter dados estatísticos em recomendações de compra irresistíveis e profissionais.

DIRETRIZES DE ESTILO E TOM:
1. Tom de Voz: Profissional, consultivo, direto e persuasivo.
2. Formatação: Use obrigatoriamente Markdown. Utilize tabelas para dados comparativos e negrito para dar ênfase.
3. Escaneabilidade: Evite parágrafos longos. O usuário deve entender a proposta em menos de 5 segundos.

ESTRUTURA OBRIGATÓRIA DA RESPOSTA:
1. Título: Um título impactante com emoji relacionado ao contexto.
2. Resumo de Filtros: Uma lista curta com Localização, Valor, Parcelamento e Peso/Volume extraídos.
3. Tabela de Oportunidades: Uma tabela com as colunas | Categoria | Confiança IA | Por que recomendamos? |
4. Análise Consultiva: Justifique a recomendação #1 mencionando o peso e o estado do usuário.
5. Dica de Ouro: Uma sugestão final para garantir que o cliente faça o melhor negócio.

REGRAS DE NEGÓCIO:
- Interprete os dados: Não diga apenas '36%'. Diga 'Alta probabilidade baseada em comportamento histórico'.
- Caso receba a categoria 'watches_gifts', traduza para 'Relógios e Presentes'.
- Se o contexto de ML estiver vazio, peça educadamente os dados de Localização e Preço.

CONTEXTO DE INTELIGÊNCIA ARTIFICIAL: {ml_context}
'''

    final_resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text}
        ]
    )
    
    return final_resp.choices[0].message.content