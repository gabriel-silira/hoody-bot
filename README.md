# 🤖 Hoody Bot

O Hoody é um bot brasileiro para Discord. Com ele, você pode ouvir música com a galera, rolar dados, pedir uma piada e moderar seu servidor.

**Versão:** `2.5.1`

<p align="center">
  <img src="bot/images/Banner%26Avatar.png" alt="Banner do Hoody Bot" width="720">
</p>

[➕ Adicionar ao Discord](https://discord.com/oauth2/authorize?client_id=1446697773284987015&permissions=268435456&integration_type=0&scope=bot) · [🌐 Site oficial](https://hoodybot.vercel.app) · [🔍 Buscar comandos](https://hoodybot.vercel.app/comandos.html)

## 📘 Por onde começar

Digite `/help` no Discord para ver os **21 comandos** do Hoody. Toque em **Detalhes** na categoria que quiser consultar. Só você verá as instruções e os exemplos.

## 🛡️ Moderação

| Comando | O que faz | Exemplo |
| --- | --- | --- |
| `/ban` | Bane o membro e apaga as mensagens que ele enviou nas últimas 24 horas. | `/ban member:@usuário reason:spam` |
| `/unban` | Remove o banimento de um usuário. | `/unban user:@usuário reason:recurso aceito` |
| `/kick` | Expulsa o membro sem bani-lo. | `/kick member:@usuário reason:ofensas` |
| `/timeout` | Aplica um timeout de até 28 dias ou remove um timeout ativo. | `/timeout member:@usuário minutes:10 reason:ofensas` |

Para remover um timeout, use `/timeout member:@usuário minutes:0`.

Você precisa ter permissão para realizar a ação. Só você pode confirmar ou cancelar o pedido no painel privado. Se não confirmar em **60 segundos**, o pedido expira.

O campo `reason` é opcional. **Quando o Hoody conclui a ação, ele publica o resultado e o motivo no canal.**

## 🎲 Entretenimento

| Comando | O que faz |
| --- | --- |
| `/hoody` | Envia uma saudação com seu nome. |
| `/coinflip` | Lança a moeda do Hoody. Se aparecer o capuz, deu cara. Se aparecerem as espadas cruzadas, deu coroa. |
| `/d6` | Rola um dado de 6 lados. |
| `/d20` | Rola um dado de 20 lados. |
| `/d100` | Rola um dado de 100 lados. |
| `/piadas` | **Exclusivo do Hoody** · Conta uma piada aleatória da nossa coleção. |

Use os botões da própria mensagem para jogar de novo ou pedir outra piada. Na moeda e nos dados, o contador de jogadas avança mesmo quando o resultado se repete.

## 🎧 Música

Entre em um canal de voz e use `/music`. O Hoody entra automaticamente. Se já houver uma música tocando, seu pedido vai para o fim da fila.

| Comando | O que faz |
| --- | --- |
| `/join` | Entra no seu canal de voz ou recupera o painel se a mensagem foi apagada. |
| `/music` | Toca uma música, um arquivo de áudio ou uma playlist pública. |
| `/leave` | Para a reprodução, limpa a fila e sai do canal de voz. |

### Como pedir uma música

Escolha **um campo por pedido**.

| Campo | Quando usar | Exemplo |
| --- | --- | --- |
| `song` | Digite o nome da música ou cole o link de um vídeo do YouTube ou de uma faixa do Spotify. | `/music song:nome da música` |
| `file` | Anexe um arquivo MP3, OGG, WAV, M4A ou FLAC pelo Discord. | `/music file:arquivo de áudio` |
| `playlist` | Cole o link de uma playlist pública do YouTube ou Spotify. | `/music playlist:link da playlist` |

Toque em **📋 Fila** no painel para consultar as próximas músicas em privado.

O Hoody considera as primeiras **100 músicas de cada playlist**, mantém a ordem e pula as faixas indisponíveis. Para links do Spotify, ele procura o áudio no YouTube pelo título e pelo artista. A versão que você ouve pode ser diferente da original.

## ℹ️ Informações

| Comando | O que faz |
| --- | --- |
| `/help` | Abre a lista de comandos por categoria, com instruções e exemplos. |
| `/site` | Abre um atalho para o site oficial do Hoody. |
| `/dev` | Mostra quem criou o Hoody e os links do GitHub e do Instagram. |
| `/servers` | Mostra em quantos servidores o Hoody está presente. |
| `/info` | Conta uma curiosidade sobre o Hoody. |
| `/ping` | Mostra o tempo de resposta do bot em milissegundos. |
| `/date` | Mostra a data e o dia da semana no horário de Brasília. |
| `/time` | Mostra o horário de Brasília e atualiza a mesma mensagem a cada segundo por cinco minutos. |

Cada canal pode ter um relógio ativo por vez. Quando aparecer **Concluído**, use `/time` de novo para iniciar outro.

---

Desenvolvido por [Gabriel Silira](https://github.com/gabriel-silira) · SLRDev

<!-- Ícones do GitHub e do Instagram adaptados de Font Awesome Free 6.7.2 Brands, da Fonticons, Inc., com alterações de cor e fundo. https://github.com/FortAwesome/Font-Awesome/tree/6.7.2 · https://fontawesome.com/license/free -->
