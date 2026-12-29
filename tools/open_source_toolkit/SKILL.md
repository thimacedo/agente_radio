---
name: fontes-publicas-e-midia
description: Consulte dados públicos brasileiros, extraia páginas públicas com cautela, valide referências ABNT e execute preflight de mídia/Resolve quando isso for útil, sem interferir no pipeline principal.
---

# Fontes públicas e mídia

Use este guia apenas para tarefas que realmente necessitem consulta pública brasileira, leitura de páginas web, referências bibliográficas, análise de mídia ou pré-verificação do DaVinci Resolve.

1. Leia o [kit canônico](https://github.com/thimacedo/agente_radio/tree/main/tools/open_source_toolkit) e a documentação específica; não suponha que a ferramenta esteja instalada.
2. Se a tarefa envolver dados brasileiros, prefira dados oficiais e use BrasilAPI apenas em consultas públicas pontuais. Não encaminhe dados pessoais nem URLs privadas.
3. Markdowner é auxiliar de leitura de páginas públicas, nunca fonte final. Não use filtro por LLM ou crawler. Confirme conteúdo, números, datas e citações no original.
4. Para editar no Resolve, valide projeto, timeline e FPS com o preflight somente leitura, usando o interpretador embarcado. Confirme a API local; não execute em timeline errada nem substitua o runtime.
5. Para separar áudio, use exclusivamente material fornecido/autorizado e estágio isolado. Bandit-v2 é piloto bloqueado até GPU CUDA, licença dos pesos e validação comprovadas; não instale na rádio.
6. Use ABNT em referências quando solicitado, nunca reescreva locução automaticamente. Não fabrique metadados bibliográficos. 
7. Antes de qualquer operação, revalide autorização, ambiente e integridade. Não viole WIP, gate, controle de duplicatas ou continuidade dos projetos.
