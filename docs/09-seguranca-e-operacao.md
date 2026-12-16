# 09 — Segurança e operação

O jogo é local, sem conta, servidor ou dado pessoal. O que precisa de proteção é **o progresso do jogador**, o computador dele e o repositório público.

## Riscos
| Risco | Exemplo | Proteção |
|-------|---------|----------|
| Perda de progresso | O jogo fecha durante o salvamento | Gravação em `.tmp`, cópia `.bak`, teste que interrompe no meio |
| Save que deixa de abrir | Formato mudou numa atualização | `format_version`, migrações, saves antigos nos testes |
| Arquivo malicioso | Save ou mapa baixado da internet executa código | Só JSON e imagens, validados por modelo, com limites de tamanho; `pickle` proibido no lint |
| Dependência comprometida | Pacote falso | `uv.lock` com hashes; poucas dependências; dependência nova pede ADR ou justificativa na PR |
| Segredo publicado | Chave de um serviço de IA num commit | Nenhuma chave é necessária no jogo; `.env` ignorado; *push protection* do GitHub; hook de chave privada |
| Uso indevido de material de terceiros | Ilustração ou música sem licença | `CREDITS.csv` e `THIRD_PARTY_NOTICES.md` na mesma branch |

**Se uma chave vazar**: troque-a primeiro no serviço, depois tire do código. Apagar o commit não basta.

## Adaptações do playbook
| Playbook | Aqui |
|----------|------|
| Banco, RLS, autenticação, CSP | Não existem no jogo |
| Backup diário do banco | `.bak` do save; o código está no GitHub |
| Migrações de banco | Migrações de save, com a mesma regra: nunca editar uma publicada |
| gitleaks no pre-commit | *Push protection* do GitHub e `detect-private-key`. O hook oficial do gitleaks precisa baixar e compilar com Go; num teste de 15/12/2026 isso falhou sem acesso à rede do Go, e seria mais uma peça para manter no Windows |
| Deploy a cada merge | Build do Windows a cada tag |
| axe e WCAG | Checklist de acesso do `docs/04` |

## Originais da arte
Os arquivos editáveis das ilustrações não vão para o GitHub: são grandes e mudam muito. Guarde-os em **dois lugares** (por exemplo, seu PC e uma nuvem). Perder o original significa refazer a pintura para qualquer ajuste.

## Log
`%LOCALAPPDATA%\ZehenyaChronicles\logs\`, com os 5 últimos arquivos. Guarda versão, semente, cena e erro. Não sai do computador sozinho: a tela de erro mostra o caminho para o jogador enviar, se quiser.

## Empacotar
- **PyInstaller**, em modo pasta (`onedir`), entregue como `.zip`.
- O build roda no GitHub Actions, em Windows, ao criar uma tag.
- `data/` e `assets/` (sem `references/`) vão junto.
- Todo acesso a arquivo passa por `app/paths.py`, que funciona no código e no executável.
- O executável sem assinatura pode gerar um aviso do Windows. A decisão sobre assinatura é da F4-03.

## Checklist de release
Copie para uma seção "Release vX.Y.Z" e anote o resultado.

- [ ] CI verde na `main`.
- [ ] `check_content.py` e `check_assets.py` sem erros; lista de provisórios conferida.
- [ ] RNF medidos no seu Windows e registrados no `docs/10`.
- [ ] Todos os saves de `tests/fixtures/saves/` abrem; o save desta versão foi acrescentado.
- [ ] `.zip` aberto num computador ou usuário sem Python.
- [ ] Jogado do começo ao fim da parte nova, sem travar.
- [ ] `CHANGELOG.md`, versão do `pyproject.toml` e créditos atualizados.
- [ ] Tag `vX.Y.Z` criada depois do merge.

## Manutenção
| Quando | O quê |
|--------|-------|
| Ao fim de cada fase | `uv lock --upgrade` numa branch própria, com testes e build |
| Ao fim de cada fase | Conferir provisórios, catálogo e "Ideias" do `docs/10` |
| Uma vez por ano | Avaliar a versão nova do Python |
