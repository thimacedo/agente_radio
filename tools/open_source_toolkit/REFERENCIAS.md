# Referências, formação e manutenção

## ABNT Citation
Projeto [abnt-citation](https://github.com/danielnichiata96/abnt-citation), [registro npm](https://www.npmjs.com/package/abnt-citation/v/1.6.0): licença MIT, versão fixada 1.6.0, Node ≥18, sem dependências de execução declaradas. Integridade do tarball do registry: SHA1 941fa4aea4f9f798176d9e4213ef105413663155; SRI sha512-Vb8rEmZVZNJAIyhL+V6uoVKmAu5r+rqk5HDfTtPFljR8wnsuRKvleUs/qqRapAj8RZYYWuDeMUGltlvBD1nc8g==. A versão foi instalada **somente em ambiente temporário isolado da nuvem**, scripts desativados, e 9/9 testes passaram com Node 24.24.0/npm 11.21.3. Não é dependência da rádio/TV e não está instalada nas estações por este kit.

Aplicação: referências de relatórios, pesquisas, documentação editorial e trabalhos pessoais. Não é buscador de fontes, verificador de fatos ou formatador completo de todas as espécies jurídicas. Consultar os dados reais da origem (autoria, instituição, título, data, URL/DOI, página, julgados etc.) e validar a referência final segundo o tipo e norma aplicável. Não inventar elementos bibliográficos, não inserir citações automaticamente na locução/GC. Use os helpers para normalização, particularmente instituições e nomes brasileiros, sempre com tipo explícito. A saída pode conter HTML de itálico e precisa de escape/sanitização se renderizada. 

Uso opt-in a partir de uma cópia isolada da pasta [abnt/](abnt/), sem instalar globalmente, conferir o pin/lock antes de qualquer execução:
```bash
npm ci --ignore-scripts --no-audit --no-fund
node abnt.test.mjs
```
Se o lock não estiver disponível ou a integridade divergir, não instale nem troque a versão automaticamente. Consulte a API da versão fixada. Em caso de mudança futura, repetir testes em ambiente separado, antes de adoção.

## Universidade Livre
[Ciência da Computação — Universidade Livre](https://github.com/Universidade-Livre/ciencia-da-computacao), MIT, currículo aberto em português, [FAQ](https://github.com/Universidade-Livre/ciencia-da-computacao/blob/main/FAQ.md). Não concede diploma. Não é necessário instalar ou reproduzir o conteúdo; seguir referências conforme interesse. Sugestão de aprendizagem prática, 2 sessões de 30 min por semana, sem comprometer prazos reais:
- Semana 1: Git/GitHub e Python. Exercício com manifesto de hashes em fixtures, sem apagar arquivos.
- Semana 2: bancos de dados e SQL. Índice de fila/consulta em SQLite de laboratório; distinguir ausência de informação de inexistência.
- Semana 3: redes e sistemas operacionais. Entender logs, USB, rede e streaming; testes somente leitura/conservadores.
- Semana 4: engenharia de software e sistemas distribuídos. Testes, checkpoints, locks, idempotência, retomada simulada e recuperação de falha.
Escolha a trilha conforme a demanda concreta; nenhum estudo é agendado automaticamente.

## GitHub Brasil
[github/brasil](https://github.com/github/brasil) está arquivado (desde 15/06/2026 conforme metadados públicos verificados), portanto referência histórica, não dependência. [Guias Open Source em português](https://opensource.guide/pt/) como leitura ativa de segurança, colaboração e documentação.
Checklist para projetos próprios:
- README com requisitos e comandos reais, licença e links vigentes; evitar duplicar regras.
- Testar com fixtures e em ambiente isolado; issue ou nota de mudança com evidência/limites.
- Dependências fixadas e revisões auditáveis; manter versões originais, evitar publicação de dados privados.
- Separar estado operacional privado de documentação pública, usar revisão independente e preservar rollback.
- Não presumir disponibilidade atual de eventos, comunidades, ofertas ou benefícios estudantis do repositório arquivado.

