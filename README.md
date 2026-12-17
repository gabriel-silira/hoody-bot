# <img src="bot/images/HoodyAvatar.png" width="44" height="44" alt=""> Hoody Bot

**Versão 3.0.1** · 21 comandos para o Discord

O Hoody é um bot brasileiro que ajuda a moderar seu servidor, toca músicas no canal de voz e anima o chat com dados, cara ou coroa e piadas. Você também pode consultar a data, acompanhar o horário de Brasília e conferir a latência do bot.

<p align="center">
  <img src="bot/images/HoodyBanner.png" alt="Estrela cadente sobre o horizonte azul do Hoody" width="680">
</p>

[➕ Adicionar ao Discord](https://discord.com/oauth2/authorize?client_id=1446697773284987015&permissions=268435456&integration_type=0&scope=bot) · [🌐 Site oficial](https://hoodybot.vercel.app) · [🔍 Buscar comandos](https://hoodybot.vercel.app/comandos)

## 📘 Por onde começar

1. Clique em **Adicionar ao Discord** acima, escolha o servidor e confira as permissões.
2. Digite `/help` no chat e selecione o comando do Hoody.
3. Toque em **Detalhes** em Moderação, Música, Entretenimento ou Utilidades. Só você verá as instruções e os exemplos da categoria.

## 🌌 O site do Hoody na versão 3.0.1

O Hoody ganhou um novo visual, com capa ao vento e céu estrelado. O site funciona no computador e no celular e respeita a preferência de movimento reduzido do dispositivo.

- [Conheça o Hoody](https://hoodybot.vercel.app/?secao=conheca) e experimente um timeout, role dados, lance a moeda ou consulte o relógio. Na aba **Música**, você pode ouvir três faixas de exemplo e testar o reprodutor.
- [Abra a central de ajuda](https://hoodybot.vercel.app/?secao=ajuda) para navegar pelas categorias do `/help` e ver o que aparece ao tocar em **Detalhes**.
- [Explore os 21 comandos](https://hoodybot.vercel.app/comandos). Pressione `/` para abrir a busca, digite um nome ou uma palavra como `silenciar` e pressione **Enter**. Cada guia tem instruções, exemplos para copiar, dúvidas frequentes, uma simulação e um link para compartilhar.

As simulações acontecem no navegador. Você pode testar os comandos sem enviar mensagens ao Discord, moderar membros reais ou entrar em um canal de voz. Se abrir um endereço que não existe, a página 404 do Hoody leva você de volta ao início ou ao guia.

## 🛡️ Moderação

| Comando | O que faz | Exemplo |
| --- | --- | --- |
| `/ban` | Bane o membro e apaga as mensagens que ele enviou nas últimas 24 horas. | `/ban member:@usuário reason:spam` |
| `/unban` | Remove o banimento de um usuário. | `/unban user:@usuário reason:recurso aceito` |
| `/kick` | Expulsa o membro sem bani-lo. | `/kick member:@usuário reason:ofensas` |
| `/timeout` | Aplica um timeout de até 28 dias ou remove um timeout ativo. | `/timeout member:@usuário minutes:10 reason:ofensas` |

Para remover um timeout antes do prazo, defina a duração como zero.

```text
/timeout member:@usuário minutes:0
```

Você e o Hoody precisam das permissões necessárias para a ação. Confira o usuário, o motivo e, no caso de timeout, a duração. Só você pode confirmar ou cancelar o pedido no painel privado. Ele expira em **60 segundos**.

O campo `reason` é opcional. **Quando o Hoody conclui a ação, ele publica o resultado e o motivo no canal.**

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
| `file` | Anexe um arquivo MP3, OGG, WAV, M4A ou FLAC pelo Discord. | `/music file:arquivo.mp3` |
| `playlist` | Cole o link de uma playlist pública do YouTube ou Spotify. | `/music playlist:link da playlist` |

O Hoody considera as primeiras **100 músicas de cada playlist**, mantém a ordem e pula as faixas indisponíveis. Para links do Spotify, ele procura o áudio no YouTube pelo título e pelo artista. A versão que você ouve pode ser diferente da original.

### Controles do reprodutor

No mesmo canal de voz do Hoody, acompanhe a posição da faixa e as próximas músicas no painel. Os controles ficam em três linhas.

| Linha | Botões |
| --- | --- |
| 1 | ⏪ Voltar 10 segundos · ⏩ Avançar 10 segundos |
| 2 | ⏸️ Pausar ou ▶️ Retomar · 📋 Fila |
| 3 | ⏮️ Anterior · 🔂 Repetir · ⏭️ Próxima |

Toque em **Fila** para consultar a lista em privado, com até 25 faixas por página. **Repetir** mantém a faixa atual em reprodução até você desativar a opção.

## 🎲 Entretenimento

| Comando | O que faz |
| --- | --- |
| `/hoody` | Envia uma saudação com seu nome e links para o site e os comandos. |
| `/coinflip` | Lança a moeda do Hoody. Se aparecer o capuz, deu cara. Se aparecerem as espadas cruzadas, deu coroa. |
| `/d6` | Rola um dado de 6 lados. |
| `/d20` | Rola um dado de 20 lados. |
| `/d100` | Rola um dado de 100 lados. |
| `/piadas` | **Exclusivo do Hoody** · Conta uma piada aleatória da nossa coleção. |

Use os botões da própria mensagem para jogar de novo ou pedir outra piada. Na moeda e nos dados, o contador de jogadas avança mesmo quando o resultado se repete. Com permissão para anexar arquivos, o Hoody mostra a animação e a imagem do resultado. Sem essa permissão, o sorteio continua funcionando em texto.

## 🧰 Utilidades

| Comando | O que faz |
| --- | --- |
| `/help` | Abre a lista de comandos por categoria, com instruções e exemplos. |
| `/site` | Mostra os atalhos para o site e o guia de comandos. Se o canal permitir anexos, inclui o novo banner. |
| `/dev` | Mostra quem criou o Hoody e os links do GitHub e do Instagram. |
| `/servers` | Mostra em quantos servidores o Hoody está presente e oferece um convite para adicioná-lo a outro servidor. |
| `/info` | Conta uma curiosidade sobre o Hoody e permite pedir outra na mesma mensagem. |
| `/ping` | Mostra o tempo de resposta do bot em milissegundos. |
| `/date` | Mostra a data e o dia da semana no horário de Brasília. |
| `/time` | Mostra o horário de Brasília e atualiza a mesma mensagem a cada segundo por cinco minutos. |

Cada canal pode ter um relógio ativo por vez. Quando aparecer **Concluído**, use `/time` de novo para iniciar outro.

---

Desenvolvido por [Gabriel Silira](https://github.com/gabriel-silira) · SLRDev

<!-- Ícones do GitHub e do Instagram adaptados de Font Awesome Free 6.7.2 Brands, da Fonticons, Inc., com alterações de cor e fundo. https://github.com/FortAwesome/Font-Awesome/tree/6.7.2 · https://fontawesome.com/license/free -->
