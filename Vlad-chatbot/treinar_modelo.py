import pandas as pd
import numpy as np
import pickle
import os
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import HistGradientBoostingClassifier

# --- CONFIGURAÇÃO DE CAMINHOS ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

def load(name):
    caminho = os.path.join(DATA_DIR, name)
    if not os.path.exists(caminho):
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")
    return pd.read_csv(caminho)

print("🚀 Iniciando processamento para Modelo Simplificado (6 Features)...")

# 1. Carga das Tabelas Relacionais
customers = load('olist_customers_dataset.csv')
items     = load('olist_order_items_dataset.csv')
payments  = load('olist_order_payments_dataset.csv')
reviews   = load('olist_order_reviews_dataset.csv')
orders    = load('olist_orders_dataset.csv')
products  = load('olist_products_dataset.csv')
sellers   = load('olist_sellers_dataset.csv')
trans     = load('product_category_name_translation.csv')

# 2. Agregações Inteligentes
print("📊 Cruzando bases de dados...")
rev_agg = reviews.groupby('order_id')['review_score'].mean().reset_index()
pay_agg = payments.groupby('order_id')['payment_installments'].max().reset_index()

# 3. O Grande Join (Relacionando tudo)
df = items.merge(orders, on='order_id') \
          .merge(customers, on='customer_id') \
          .merge(products, on='product_id') \
          .merge(sellers, on='seller_id') \
          .merge(rev_agg, on='order_id', how='left') \
          .merge(pay_agg, on='order_id', how='left') \
          .merge(trans, on='product_category_name', how='left')

# 4. Engenharia de Atributos
print("🧠 Criando as variáveis de decisão...")

# Tradução e Limpeza básica
df['category'] = df['product_category_name_english'].fillna(df['product_category_name'])

# Cálculo Físico de Volume
df['product_volume_cm3'] = df['product_length_cm'] * df['product_height_cm'] * df['product_width_cm']

# Limpeza: Mantemos apenas o necessário para as 6 colunas finais
df = df.dropna(subset=['category', 'product_weight_g', 'payment_installments', 'product_volume_cm3'])

# 5. Filtro das Top 10 Categorias
top_10 = df['category'].value_counts().nlargest(10).index
df = df[df['category'].isin(top_10)].copy()

# 6. Encoding
le_state = LabelEncoder()
df['customer_state_enc'] = le_state.fit_transform(df['customer_state'])

le_cat = LabelEncoder()
df['cat_encoded'] = le_cat.fit_transform(df['category'])

# --- LISTA FINAL DAS 6 FEATURES SELECIONADAS ---
features = [
    'customer_state_enc', 
    'price', 
    'freight_value', 
    'product_weight_g', 
    'payment_installments',
    'product_volume_cm3'
]

X = df[features]
y = df['cat_encoded']

# 7. Treinamento com HistGradientBoosting
print(f"🏗️ Treinando HistGradient com {len(features)} variáveis...")

clf = HistGradientBoostingClassifier(
    max_iter=300,              
    max_depth=12,              
    l2_regularization=1.5,     
    random_state=42
)

clf.fit(X, y)

# 8. Salvamento do Pacote
pacote = {
    'modelo': clf,
    'le_state': le_state,
    'le_cat': le_cat,
    'features': features,
    'medias': X.median().to_dict() 
}

with open(os.path.join(DATA_DIR, 'modelo_expert.pkl'), 'wb') as f:
    pickle.dump(pacote, f)

print("✅ Modelo de 6 Features gerado com sucesso!")