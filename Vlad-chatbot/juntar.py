import pandas as pd

# 1. Carregando as bases originais
# Certifique-se de que os arquivos estão na mesma pasta que este script
orders = pd.read_csv('olist_orders_dataset.csv')
items = pd.read_csv('olist_order_items_dataset.csv')
products = pd.read_csv('olist_products_dataset.csv')
customers = pd.read_csv('olist_customers_dataset.csv')
category_translation = pd.read_csv('product_category_name_translation.csv')
reviews = pd.read_csv('olist_order_reviews_dataset.csv')

# 2. Traduzindo Categorias (Português -> Inglês)
products = products.merge(category_translation, on='product_category_name', how='left')
# Se não tiver tradução, mantém o original
products['product_category'] = products['product_category_name_english'].fillna(products['product_category_name'])
# Selecionando apenas colunas úteis
products = products[['product_id', 'product_category', 'product_weight_g', 'product_photos_qty']]

# 3. Unindo as Tabelas (O "Join" Mágico)
# Orders + Customers (para ter a localização)
orders_customers = orders.merge(customers, on='customer_id', how='inner')

# + Items (para ter o produto comprado)
orders_items = orders_customers.merge(items, on='order_id', how='inner')

# + Products (para ter a categoria)
full_data = orders_items.merge(products, on='product_id', how='inner')

# + Reviews (Média da nota do pedido - Opcional, mas útil)
reviews_agg = reviews.groupby('order_id')['review_score'].mean().reset_index()
full_data = full_data.merge(reviews_agg, on='order_id', how='left')

# 4. Limpeza Final
# Mantém apenas pedidos entregues
full_data = full_data[full_data['order_status'] == 'delivered']

# Seleciona as colunas da Tabela Mestre
master_table = full_data[[
    'order_id', 
    'customer_unique_id', 
    'customer_city', 
    'customer_state', 
    'price', 
    'freight_value', 
    'product_category', 
    'review_score', 
    'order_purchase_timestamp'
]].copy()

# Remove linhas sem categoria (erro de cadastro)
master_table = master_table.dropna(subset=['product_category'])

# 5. Salvando o arquivo final
master_table.to_csv('olist_master_table.csv', index=False)

print("Arquivo 'olist_master_table.csv' gerado com sucesso!")
print(master_table.head())