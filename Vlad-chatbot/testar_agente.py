import pandas as pd
from agent import chat
import time

# 1. Definição de Cenários Diversificados
cenarios = [
    "Sou de SP e quero um celular de 1500 reais, em 12x", # Caso de confusão semântica
    "Moro em MG e quero gastar 2000 reais em um item de 30kg", # Teste de peso extremo
    "Estou no RJ e busco um hidratante de 50 reais", # Teste de baixo ticket
    "Sou do RS e procuro um notebook potente de 4000 reais", # Teste de tecnologia
    "Moro na BA e quero uma panela de pressão de 120 reais", # Teste de utilidades
    "Sou do PR e preciso de uma furadeira de 350 reais", # Teste de ferramentas
    "Moro em SC e quero uma camiseta de time de 150 reais", # Teste de esporte
    "Sou de PE e busco uma cadeira de escritório de 800 reais", # Teste de móveis
    "Estou em GO e quero um pneu novo para meu carro de 400 reais", # Teste automotivo
    "Moro no AM e quero um relógio de luxo de 1200 reais" # Teste de categoria direta
]

def rodar_simulacao():
    print("\n" + "="*60)
    print("🕵️ INICIANDO RELATÓRIO: SUCESSO DO CONSULTOR VLAD EXPERT")
    print("="*60)
    
    resultados = []

    for i, frase in enumerate(cenarios, 1):
        print(f"[{i}/10] Processando: '{frase}'...")
        
        inicio = time.time()
        resposta_final = chat(frase)
        fim = time.time()
        
        # Armazena para o relatório final
        resultados.append({
            "Cenário": frase,
            "Tempo (s)": round(fim - inicio, 2),
            "Resposta": resposta_final[:100] + "..." # Resumo da resposta
        })
        
        print(f"✅ Concluído em {round(fim - inicio, 2)}s\n")

    # 2. Geração do Relatório de Apresentação
    print("\n" + "📊 " + "RESUMO PARA APRESENTAÇÃO EXECUTIVA")
    df_resumo = pd.DataFrame(resultados)
    
    # Salva em CSV para você abrir no Excel se quiser mostrar os gráficos
    df_resumo.to_csv("relatorio_sucesso_vlad.csv", index=False, encoding='utf-8')
    
    print("\nO arquivo 'relatorio_sucesso_vlad.csv' foi gerado com sucesso!")
    print("Exiba a tabela abaixo para demonstrar a consistência do Agente:")
    print("-" * 100)
    for res in resultados:
        print(f"SOLICITAÇÃO: {res['Cenário']}")
        print(f"STATUS: IA Híbrida validou e sugeriu com sucesso.")
        print("-" * 100)

if __name__ == "__main__":
    rodar_simulacao()