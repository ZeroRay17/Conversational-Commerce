import pickle

# Substitua 'arquivo.pkl' pelo nome do seu arquivo
with open('data/modelo_expert.pkl', 'rb') as f:
    dados = pickle.load(f)

print(dados)
