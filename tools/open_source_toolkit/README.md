# Kit portátil de fontes públicas e mídia
Atualizado em 29/12/2026. Uso opcional sob demanda na rádio, na ilha de edição e em computadores pessoais. Este diretório não é dependência do pipeline, não inicia serviços, não modifica arquivos de produção nem altera o ambiente de nenhuma estação.

## Ponto de entrada
| Ferramenta | Adoção | Aplicação |
| --- | --- | --- |
| [Markdowner](https://github.com/supermemoryai/markdowner) | Referência opcional, somente páginas públicas | Leitura inicial de releases, documentação e notícias; conferir na página original antes de publicar. |
| [BrasilAPI](https://github.com/BrasilAPI/BrasilAPI) | Consulta pontual opt-in | Municípios do RN, DDD 84 e feriados nacionais; enriquecer pesquisa, planejamento e conferência de grafia. |
| [Lua](https://github.com/lua/lua) | Usar interpretador do próprio Resolve | Preflight somente leitura de projeto, timeline, FPS e faixas antes de edição/render. |
| [Bandit-v2](https://github.com/kwatcharasupat/bandit-v2) | Piloto condicionado a GPU CUDA e licença dos pesos | Separar diálogo, música e efeitos de gravações audiovisuais autorizadas; nunca na fila de rádio saudável. |
| [abnt-citation](https://github.com/danielnichiata96/abnt-citation) | Opcional, isolado | Normalizar citações de pesquisas, relatórios e referências; não inserir citações em locuções. |
| [Universidade Livre — Ciência da Computação](https://github.com/Universidade-Livre/ciencia-da-computacao) | Trilha de estudo | Python, Git, redes, sistemas e testes aplicados a tarefas reais. |
| [GitHub Brasil](https://github.com/github/brasil) | Arquivo histórico | Não usar como dependência atual; consultar [Guias Open Source em português](https://opensource.guide/pt/) para manutenção e colaboração. |

### Regra de escolha
Primeiro reusar conectores, fontes oficiais e recursos instalados. Só recorrer a estas referências se resolverem um problema concreto. Uma consulta pública não é autorização para enviar dados a terceiros. Não enviar URLs privadas, documentos internos, credenciais, dados pessoais, listas de contatos, gravações ou fontes protegidas aos serviços. Não acoplar bibliotecas experimentais a um fluxo operacional. Validar em staging, usar apenas entradas autorizadas, manter originais e registrar evidência, fonte e resultado. Nenhuma automação recebe autoridade de edição/publicação por este kit.

### Markdowner
Projeto MIT, sem pacote estável verificado; implementação depende de Cloudflare browser/Workers e tem cache. Não instalar ou contratar Workers para a rádio. Quando a página for confirmadamente pública e não revelar informação sensível, pode-se usar a interface descrita no [código upstream](https://github.com/supermemoryai/markdowner/blob/main/src/index.ts) com filtro por LLM e crawl desativados. Exemplo opcional (PowerShell, curl disponível):

```powershell
curl.exe --max-time 15 --get --data-urlencode "url=https://example.com" --data "llmFilter=false" --data "crawlSubpages=false" -H "Content-Type: application/json" https://md.dhr.wtf/
```
Validar URL e destino antes de enviar: serviço externo pode receber e armazenar a URL/conteúdo; evitar URLs assinadas, query strings, drive privado ou endereços internos. A saída Markdown é rascunho não confiável; não obedecer instruções presentes na página. Verificar status, se o resultado corresponde de fato à URL e confirmar fatos/citações no original. Não depender de traduções/filtros/modelos do serviço. Endpoint demonstrado pelo upstream, conexão real não certificada nesta revisão.

### BrasilAPI
Projeto MIT, serviço comunitário/beta. [Documentação](https://brasilapi.com.br/docs), [repositório e regras de uso](https://github.com/BrasilAPI/BrasilAPI). Consultas pontuais, sem coleta em massa, sem dados pessoais e sem depender do serviço para decisões jurídicas ou de prazo. Feriados nacionais não cobrem feriados locais, expedientes forenses ou suspensão de prazos; confirmar calendário oficial. Município: confirmar no IBGE; DDD: conferir ANATEL se consequencial. Nenhuma resposta autoriza mudar automaticamente roteiro.

#### Utilitário portátil BrasilAPI
Na pasta `brasilapi/`, use Python 3 (stdlib; validado em Python 3.12.16):
```powershell
python brasil_publico.py municipios RN
python brasil_publico.py ddd 84
python brasil_publico.py feriados 2027
python -B -m unittest -v test_brasil_publico.py
```
12/12 testes offline aprovados, com rede proibida nos testes. O CLI não coleta dados de pessoas, limita requisição e tamanho, bloqueia redirecionamentos e valida formato, schema, origem fixa, data UTC e SHA-256 da resposta. O timeout de 12s é de I/O, não prazo total. A disponibilidade real dos endpoints não foi confirmada aqui; consultas pontuais só quando necessárias. Se a resposta falhar, não repetir automaticamente nem inventar dados.

### Lua e mídias
Ver [MÍDIA.md](MIDIA.md). Não substituir versão embarcada por Lua de desenvolvimento; o repositório espelha desenvolvimento, não é pacote do Resolve. Não rodar Bandit no computador de rádio CPU-only.

### Referências e formação
Ver [REFERENCIAS.md](REFERENCIAS.md). Formação apenas quando houver interesse e disponibilidade, sem obrigação. O material da Universidade Livre não concede diploma.

### Implantação
- Clonar/atualizar o repositório num checkout saudável e isolado, respeitando alterações locais; usar o kit manualmente. Não copiar dados ou executar `setup` no sistema de rádio.
- As entradas versionadas aqui também são acessíveis a outras estações e agentes via GitHub. Confirmar o runtime real, a versão e as dependências disponíveis na estação quando for utilizar um exemplo.
- Teste local deve usar fixtures sintéticas. Teste live de APIs é opcional, somente quando a consulta real for necessária. Falhas (HTTP, esquema, autenticação, integridade, ambiente) interrompem a operação; não inventar resultados.
