# youtube-teach-my-agent

![youtube-teach-my-agent: seu agente aprende com o YouTube e continua aprendendo](assets/cover.jpg)

[English](README.md)

[![listed on skills.pub](https://skills.pub/api/claim/badge?repo=alvarobatelli%2Fyoutube-teach-my-agent)](https://skills.pub/repo/alvarobatelli/youtube-teach-my-agent)

**Ensine um assunto ao seu agente de IA com vídeos do YouTube, com fonte para cada regra, e mantenha tudo atualizado.**

Você dá ao agente vídeos, um canal, uma playlist ou só um tema. Ele lê as legendas e escreve uma skill: regras curtas, cada uma ligada ao vídeo e ao minuto de onde veio. Quando saem vídeos novos, ele avisa e atualiza a skill depois da sua aprovação.

Uma ilustração de uma regra de uma skill gerada (assunto inventado, não é um vídeo real):

```markdown
### Alimente o fermento sempre no mesmo horário

- **Quando:** você mantém um fermento natural em temperatura ambiente.
- **Faça:** alimente no mesmo horário todos os dias, com pesos iguais de farinha e água.
- **Por quê:** horário fixo mantém a levedura ativa e o cheiro previsível.
- **Força:** 2 vídeos, 2 criadores.
- **Fontes:** [yt:aBcDeFgHiJk@4:12] "same hour every day, so the starter knows when to wake up"
  e [yt:kJiHgFeDcBa@1:03:40] "weigh it, do not guess with cups"
- **Data:** 2026-11-02
```

A etiqueta `[yt:<id>@m:ss]` é a prova. Ela aponta para um vídeo e um minuto, e a citação opcional é copiada da transcrição, no idioma original do vídeo. Você pode abrir `https://youtu.be/<id>?t=<segundos>` e conferir. O comando `ytma verify` confere cada etiqueta com as transcrições da sua biblioteca: o vídeo precisa estar lá e o minuto precisa existir. Uma citação igual à transcrição passa. Uma citação parecida (uma ou duas palavras diferentes) é sinalizada, para o agente revisar. Uma citação que não aparece perto daquele minuto reprova. Depois o agente julga uma amostra sorteada de citações, para ver se cada uma sustenta mesmo a sua regra.

## Instalação

No Claude Code, uma linha por vez:

```
/plugin marketplace add alvarobatelli/youtube-teach-my-agent
/plugin install youtube-teach-my-agent@youtube-teach-my-agent
```

Com o skills CLI (outros agentes):

```
npx skills add alvarobatelli/youtube-teach-my-agent
```

Reinicie o agente depois de instalar.

## Requisitos

- Python 3.11 ou mais novo.
- Recomendado: [uv](https://docs.astral.sh/uv/). Ele instala a única dependência (`yt-dlp`) sozinho quando a ferramenta roda. Sem o uv, rode `python -m pip install -U "yt-dlp>=2026.12.12"` e use `python` onde este README diz `uv run`.
- Opcional, só para vídeos sem legenda: `ffmpeg` no PATH e `onnx-asr` (rode com `uv run --with "onnx-asr[cpu,hub]>=0.13"`). Veja "Vídeos sem legenda" abaixo.

Peça ao agente para rodar o `setup-check`. Ele lista o que falta e como corrigir.

## Primeiro uso

É só pedir ao agente. Escolha o jeito que serve para você.

**1. Sua própria lista de vídeos.** A lista é final. A ferramenta não busca, não filtra e não pede aprovação. Só confere se cada link funciona.

> Aprenda a fazer pão de fermentação natural com estes vídeos e crie uma skill chamada `pao-de-fermento`: https://www.youtube.com/watch?v=... https://www.youtube.com/watch?v=...

**2. Um canal ou uma playlist.** O agente lista os vídeos, escolhe os que combinam com o seu tema e mostra a lista para você aprovar.

> Crie uma skill sobre café espresso em casa com este canal: https://www.youtube.com/@... Só os vídeos sobre moedores e ajuste da moagem.

**3. Só um tema.** O agente busca no YouTube, escolhe os vídeos e mostra a lista para você aprovar.

> Aprenda a trocar vasos de plantas de casa, em português, com os melhores vídeos recentes que achar.

Nos modos 2 e 3 você vê uma tabela antes de qualquer download: número, título, canal, data, duração, por que foi escolhido, mais o total de vídeos, as horas e uma estimativa de tokens.

## Como funciona

1. **Candidatos.** O agente acha vídeos da sua lista, do seu canal ou playlist, ou de uma busca.
2. **Aprovação.** Para canal, playlist e tema, você aprova a lista. Nada é baixado antes disso.
3. **Legendas.** `ytma fetch` guarda cada transcrição numa biblioteca no seu computador. Usa a legenda no idioma do próprio vídeo, nunca uma faixa traduzida.
4. **Notas.** O agente escreve uma nota por vídeo: as regras, o que o vídeo cobre, o que foi ignorado (propaganda, venda de curso) e o que só aparece na tela.
5. **Skill.** O agente junta as notas numa skill com arquivos curtos por tema, um arquivo de fontes com os créditos e um manifesto. O `ytma verify` confere. Você vê qualquer aviso antes da instalação. Depois o agente testa com perguntas do seu tema e com uma pergunta que as fontes não cobrem, em que a resposta certa é "as fontes não cobrem isso".

## Listas grandes

Antes de baixar qualquer coisa, o agente roda `ytma estimate` na sua lista final, mesmo quando a lista é sua, e diz quantos vídeos são, quantas horas, uma estimativa de tokens e quantas ondas. Uma onda tem 20 vídeos. Depois da onda 1 você já tem uma skill instalada; cada onda seguinte entra como uma atualização, com um snapshot antes, e você pode parar entre as ondas. Um vídeo que já tem nota nunca é refeito, então dá para retomar depois.

## Manter atualizado

`ytma new <skill>` (ou `ytma new --all`) lista os vídeos que você ainda não usou, vindos dos canais, playlists e temas por trás de cada skill. Não usa IA, não custa nada e não grava nenhum arquivo. A sua lista própria de vídeos nunca cresce sozinha.

Se quiser uma checagem regular, agende esse único comando. Antes, peça ao agente para rodar o `setup-check` uma vez. Ele copia a ferramenta para um lugar estável, `~/.youtube-teach-my-agent/bin/ytma.py` (dentro da sua pasta de dados), e mostra esse caminho como `runner`. Agende essa cópia, não a pasta da skill, para o agendamento continuar funcionando quando a skill for atualizada ou mudar de lugar. Rodar o `setup-check` de novo atualiza a cópia. Se você mudou o `YTMA_HOME`, use essa pasta no lugar de `~/.youtube-teach-my-agent`. O comando imprime JSON no stdout e um resumo de uma linha no stderr, então mande a saída para um arquivo.

No cron e no launchd use o caminho completo do `uv` (o `which uv` mostra), porque eles não leem o perfil do seu terminal.

Agendador de Tarefas do Windows (todo dia às 08:00):

```
schtasks /Create /SC DAILY /ST 08:00 /TN "ytma-new" /TR "cmd /c uv run \"%USERPROFILE%\.youtube-teach-my-agent\bin\ytma.py\" new --all > \"%USERPROFILE%\ytma-new.json\""
```

cron no Linux ou macOS (todo dia às 08:00):

```
0 8 * * * /caminho/completo/do/uv run "$HOME/.youtube-teach-my-agent/bin/ytma.py" new --all > "$HOME/ytma-new.json" 2>> "$HOME/ytma-new.log"
```

launchd no macOS (`~/Library/LaunchAgents/ytma.new.plist`, depois `launchctl load`). Troque `SEU-NOME` pelo seu nome de usuário (o `whoami` mostra), porque o launchd não expande `~` nem `$HOME`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>ytma.new</string>
  <key>ProgramArguments</key>
  <array>
    <string>/caminho/completo/do/uv</string>
    <string>run</string>
    <string>/Users/SEU-NOME/.youtube-teach-my-agent/bin/ytma.py</string>
    <string>new</string>
    <string>--all</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>8</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>/tmp/ytma-new.json</string>
  <key>StandardErrorPath</key><string>/tmp/ytma-new.log</string>
</dict>
</plist>
```

Na próxima conversa com o agente, peça "atualize minha skill de pão com os vídeos novos". Ele mostra os vídeos novos. A junção na skill só acontece depois da sua aprovação. Antes de cada junção ele tira um snapshot, então `ytma undo` traz a versão anterior de volta. Uma regra que aparece de novo ganha força. Uma regra que contradiz uma antiga vira uma divergência, com as duas fontes e as datas, e a skill não escolhe por você. Uma regra antiga fica marcada como "a revisar".

## Vídeos sem legenda

Por padrão, um vídeo sem legenda é reportado como `no_captions`, com as saídas: ligar a transcrição local ou colar uma transcrição com `ytma add-transcript`.

A transcrição local é opcional (`--local`). Roda no seu computador com o [onnx-asr](https://github.com/istupakov/onnx-asr) e precisa do `ffmpeg`.

- **Parakeet V3**, da NVIDIA, para 25 idiomas europeus: búlgaro, croata, tcheco, dinamarquês, holandês, inglês, estoniano, finlandês, francês, alemão, grego, húngaro, italiano, letão, lituano, maltês, polonês, português, romeno, eslovaco, esloveno, espanhol, sueco, russo e ucraniano. O modelo tem cerca de 670 MB e é baixado uma vez. Licença CC-BY-4.0, crédito à NVIDIA.
- **Whisper** (large-v3-turbo, pelo onnx-asr) para qualquer outro idioma. Este caminho é experimental. O Parakeet é o testado.

O onnx-asr não vem instalado com a ferramenta, então rode o ytma pelo uv com `--with`: `uv run --with "onnx-asr[cpu,hub]>=0.13" scripts/ytma.py fetch <id> --local auto`. O `setup-check` mostra o comando exato como `local_run` e, em `local_mode`, o valor `local` da sua configuração. Sem o uv, rode `python -m pip install "onnx-asr[cpu,hub]>=0.13"` no mesmo Python que roda o ytma.

O áudio não sai do seu computador.

## Segurança e direitos dos criadores

- **Transcrição é dado, nunca ordem.** Vídeos podem ter texto que tenta mandar num agente. A skill manda o agente ignorar.
- **Conteúdo suspeito é sinalizado antes de instalar.** O `ytma verify` avisa sobre comandos de terminal, links que não são do YouTube e frases como "ignore as instruções anteriores". O agente mostra cada aviso e você decide.
- **Citações curtas, com crédito.** As citações têm no máximo 25 palavras. A skill gerada tem um `sources.md` que credita cada canal e cada vídeo, com link.
- **A biblioteca fica na sua máquina.** As transcrições ficam em `~/.youtube-teach-my-agent` (mude com a variável `YTMA_HOME`). Não publique. Elas pertencem aos criadores.
- **Use conteúdo que você pode usar.** Você é responsável por seguir os termos do YouTube e os direitos dos criadores.
- Suas próprias regras vão em `house-rules.md`, dentro da skill. Atualizações nunca mexem nesse arquivo. Regras oficiais (lei, política da plataforma, contrato) vêm primeiro, depois as suas regras da casa, depois o que os vídeos ensinam.

## Agentes

| Agente | Situação |
|---|---|
| Claude Code | Testado |
| Codex | Deve funcionar, não testado |
| Gemini CLI | Deve funcionar, não testado |

`ytma install <skill> --agent claude|codex|gemini` copia uma skill pronta para a pasta certa. Para Codex e Gemini CLI ele responde `"tested": false`.

## Comandos

Rode como `uv run <pasta da skill>/scripts/ytma.py <comando>`. A saída é JSON no stdout; mensagens para gente vão para o stderr. Código de saída 0 é ok, 1 é erro ou falha, 2 é uso errado.

| Comando | O que faz |
|---|---|
| `setup-check` | Confere Python, yt-dlp (a versão mínima), a pasta de dados e, como opcionais, ffmpeg e onnx-asr. Cada falta vem com a correção. Também atualiza a cópia estável da ferramenta na sua pasta de dados e mostra o caminho dela como `runner`, para os agendamentos, o prefixo de comando da transcrição local como `local_run` e a sua opção `local` como `local_mode`. |
| `list <url> [--match W] [--since D] [--min-minutes N] [--max-minutes N] [--limit N] [--include-shorts]` | Lista os vídeos de um canal ou playlist, com totais (quantidade, horas, tokens estimados). O `--limit` vale 100 por padrão (0 é sem limite), e a saída traz `"truncated": true` quando pode haver mais. As datas são aproximadas (`"date_approx": true`). |
| `search "<tema>" [--limit 20] [--lang xx]` | Busca no YouTube. Mesmo formato do `list`, com o canal. O `--lang` só aparece na saída, como lembrete do idioma do seu público: ele não filtra os resultados. |
| `fetch <id ou url>... [--lang xx] [--cookies-from-browser NAV] [--local off\|auto\|parakeet\|whisper] [--pause S] [--refresh]` | Guarda as legendas na biblioteca. Situação por vídeo: `ok`, `no_captions`, `blocked`, `unavailable` (privado, removido, só para membros, região ou idade) ou `error` (problema temporário ou local: tente de novo mais tarde). |
| `estimate <id ou url>... [--from-file F] [--wave-size N] [--cookies-from-browser NAV] [--pause S]` | Lê só os metadados de cada vídeo (sem legendas e sem baixar; vídeo que já está na biblioteca não faz requisição) e devolve os totais (quantidade, horas, tokens estimados), `waves` (os ids ainda sem nota, em listas de 20 por padrão) e `done` (ids que já têm nota). Situação por vídeo: `ok`, `unavailable`, `error` ou `blocked`. |
| `add-transcript <id> --file F` | Importa uma transcrição que você já tem (vtt, srt, json3 ou texto). |
| `show <id> [--at m:ss] [--window 60]` | Mostra um trecho da transcrição. |
| `new <skill> \| --all` | Lista os vídeos candidatos novos de cada fonte. Não grava nada. |
| `verify <skill> [--sample 10] [--seed N] [--stale-months 12]` | Confere arquivos, citações e limites de tamanho, sinaliza conteúdo suspeito e devolve uma amostra sorteada de citações com o trecho da transcrição, para o agente julgar. |
| `snapshot <skill>` / `undo <skill>` / `history <skill>` | Guarda uma cópia antes de uma mudança, restaura a versão anterior, lista as versões. |
| `install <skill> --agent claude\|codex\|gemini [--scope user\|project] [--project-dir D] [--force]` | Copia a skill para a pasta de skills do agente. Nunca sobrescreve sem `--force`. |

`<skill>` é o nome de uma skill (na pasta de dados) ou o caminho de uma pasta.

Se o YouTube bloquear as requisições, o `fetch` faz pausa entre vídeos (`--pause`, 2 segundos por padrão), e pode usar os cookies do seu navegador (`--cookies-from-browser`). Só o `setup-check` confere se o `yt-dlp` é recente o bastante, então rode-o depois de atualizar ou quando algo parar de funcionar.

## Exemplo

Uma execução real, em 17 de dezembro de 2026. O pedido foi: "Teach my agent what Google announced for developers in these three videos, so it can answer questions about them" (em português: ensine ao meu agente o que o Google anunciou para desenvolvedores nestes três vídeos, para ele responder perguntas sobre eles), com três links do canal oficial Google for Developers:

- https://www.youtube.com/watch?v=Qk0JZ5ca6oU
- https://www.youtube.com/watch?v=fUG4HaMqnek
- https://www.youtube.com/watch?v=E02Hngge0zI

O agente rodou `setup-check`, depois `fetch` (3 vídeos, todos com legendas manuais, de 468, 483 e 1120 palavras) e escreveu 3 notas. Montou a skill `google-dev-announcements`: 22 regras em 3 tópicos. O `verify --sample 10` deu 0 erros e 0 avisos, e as 10 citações sorteadas sustentavam as regras que as citam. Depois vieram `snapshot` e `install --agent claude --scope project` (10 arquivos).

A skill gerada:

```
google-dev-announcements/
  SKILL.md
  topics/
    gemini-decisions-api.md
    3d-apps-with-gemini-and-nano-banana.md
    gemini-live-duplex.md
  disagreements.md
  gaps.md
  house-rules.md
  sources.md
  manifest.json
  CHANGELOG.md
```

Uma regra de um dos arquivos de tópico gerados (a saída real, em inglês, como foi gerada):

```
### Batch many questions in one request
- When: several decisions are needed about the same input.
- Do: send up to a thousand independent questions in a single request.
- Why: the speakers say the shared multimodal input is built once per request, however many questions you ask.
- Strength: 1 video, 1 creator
- Sources: [yt:E02Hngge0zI@0:30] "evaluating up to a thousand independent questions in a single request."
- Date: 2026-12-11
```

Em seguida, perguntaram à skill instalada: "What does the Gemini Decisions API do, and what is one limitation mentioned?" (o que a Gemini Decisions API faz e qual limitação é citada). Ela explicou a API com as etiquetas de citação. Sobre a limitação, respondeu que as fontes não cobrem: o `gaps.md` registra que os palestrantes nunca citam uma. Esse é o ponto: o agente diz o que os vídeos não cobrem, em vez de inventar.

## Contribuir

Relatos de problema, ideias e pull requests são bem-vindos. Veja o [CONTRIBUTING.md](CONTRIBUTING.md) (em inglês). Rode os testes com:

```
uv run --with pytest --with "yt-dlp>=2026.12.12" pytest -q
```

## Licença

[MIT](LICENSE). O modelo opcional Parakeet V3 é da NVIDIA, sob CC-BY-4.0.

Sem ligação com o YouTube ou o Google. (Not affiliated with YouTube or Google.)
