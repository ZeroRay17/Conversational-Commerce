import pandas as pd
import numpy as np
import os
import pickle
import seaborn as sns
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# --- CONFIGURAÇÃO DE CAMINHOS ---
diretorio_atual = os.path.dirname(os.path.abspath(__file__))
pasta_dados = os.path.join(diretorio_atual, 'data')
caminho_modelo = os.path.join(pasta_dados, 'modelo_expert.pkl')

def ler_csv(nome):
    return pd.read_csv(os.path.join(pasta_dados, nome))

print("1/4 - Carregando Pacote de Inteligência (.pkl)...")
if not os.path.exists(caminho_modelo):
    print(f"❌ ERRO: O ficheiro {caminho_modelo} não foi encontrado!")
    exit()

with open(caminho_modelo, 'rb') as f:
    pacote = pickle.load(f)

# Extração dos componentes do modelo
modelo = pacote['modelo']
le_state = pacote['le_state']
le_cat = pacote['le_cat']
features_treinadas = pacote['features']

print(f"✅ Modelo carregado com sucesso! Validando {len(features_treinadas)} variáveis.")

print("2/4 - Processando dados para validação técnica...")
try:
    # Carga das tabelas necessárias para as 8 variáveis
    orders = ler_csv('olist_orders_dataset.csv')
    items = ler_csv('olist_order_items_dataset.csv')
    products = ler_csv('olist_products_dataset.csv')
    customers = ler_csv('olist_customers_dataset.csv')
    payments = ler_csv('olist_order_payments_dataset.csv')
    trans = ler_csv('product_category_name_translation.csv')
except Exception as e:
    print(f"❌ Erro ao ler os ficheiros CSV: {e}")
    exit()

# --- ENGENHARIA DE DADOS (Igual ao Treino) ---
pay_agg = payments.groupby('order_id')['payment_installments'].max().reset_index()

df = items.merge(orders, on='order_id') \
          .merge(products, on='product_id') \
          .merge(customers, on='customer_id') \
          .merge(pay_agg, on='order_id', how='left') \
          .merge(trans, on='product_category_name', how='left')

df['category'] = df['product_category_name_english'].fillna(df['product_category_name'])

# Cálculos de Volume e Densidade
df['product_volume_cm3'] = df['product_length_cm'] * df['product_height_cm'] * df['product_width_cm']
df['product_density'] = df['product_weight_g'] / (df['product_volume_cm3'] + 1)

# Limpeza de nulos nas colunas utilizadas
df = df.dropna(subset=['category', 'product_weight_g', 'payment_installments', 'product_description_lenght'])

# Filtrar apenas as categorias que o modelo conhece (Top 10)
df = df[df['category'].isin(le_cat.classes_)].copy()

# Encodings (Utilizando os tradutores originais do treino)
df['customer_state_enc'] = df['customer_state'].map(
    lambda x: le_state.transform([x])[0] if x in le_state.classes_ else le_state.transform(['SP'])[0]
)
df['cat_encoded'] = le_cat.transform(df['category'])

# Seleção do vetor de features
X = df[features_treinadas]
y = df['cat_encoded']

# Separação de teste (30% dos dados que o modelo nunca viu)
_, X_test, _, y_test = train_test_split(X, y, test_size=0.3, random_state=42)

print("3/4 - Executando predições de teste...")
y_pred = modelo.predict(X_test)

acuracia = accuracy_score(y_test, y_pred)
print(f"\n🚀 RESULTADO DA ACURÁCIA: {acuracia:.2%}")

print("\n--- Relatório de Performance por Categoria ---")
print(classification_report(y_test, y_pred, target_names=le_cat.classes_))

# 4/4 - Matriz de Confusão com Descrições de Eixos
print("4/4 - Gerando Mapa de Performance...")
plt.figure(figsize=(12, 10))
matriz = confusion_matrix(y_test, y_pred)

sns.heatmap(matriz, annot=True, fmt='d', cmap='YlGnBu', 
            xticklabels=le_cat.classes_, yticklabels=le_cat.classes_)

# Títulos e Descrições detalhadas
plt.title('Matriz de Confusão: Modelo Equilibrado (8 Variáveis)', fontsize=15, pad=20)
plt.ylabel('CATEGORIA REAL (O que o dado histórico confirma)', fontsize=12, fontweight='bold')
plt.xlabel('PREDIÇÃO DO MODELO (O que o algoritmo recomendou)', fontsize=12, fontweight='bold')

# Nota explicativa
plt.figtext(0.5, 0.01, 
            "Eixo Vertical (Y): A verdade real dos pedidos da Olist.\n"
            "Eixo Horizontal (X): A classificação feita pela Inteligência Artificial.\n"
            "A diagonal principal (do canto superior esquerdo ao inferior direito) mostra os acertos exatos.", 
            ha="center", fontsize=10, bbox={"facecolor":"blue", "alpha":0.1, "pad":5})

plt.tight_layout()
plt.show()