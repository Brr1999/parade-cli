(function(){
  const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
  let player_idx = null;

  function log(msg){
    const el = document.getElementById('log');
    el.innerText = msg + '\n' + el.innerText;
  }

  function renderState(state){
    // board
    const boardEl = document.getElementById('board');
    boardEl.innerHTML = '';
    state.board.forEach((c, i) => {
      const d = document.createElement('div');
      d.className = 'card ' + c.color;
      d.innerText = c.value + ' (' + c.color + ')';
      boardEl.appendChild(d);
    });

    // players (summary)
    const playersEl = document.getElementById('players');
    playersEl.innerHTML = '';
    state.players.forEach((p, idx) => {
      const pdiv = document.createElement('div');
      pdiv.innerHTML = `<strong>${p.name}</strong> - mano: ${p.hand_count} / capturadas: ${p.captured_count}`;
      // mostrar pequeñas miniaturas de las cartas capturadas
      const caps = document.createElement('div');
      p.captured.forEach(c => {
        const cd = document.createElement('span');
        cd.className = 'card ' + c.color;
        cd.style.padding = '4px 6px';
        cd.style.fontSize = '0.9em';
        cd.innerText = c.value;
        caps.appendChild(cd);
      });
      pdiv.appendChild(caps);
      playersEl.appendChild(pdiv);
    });

    // my hand (if I am a player)
    const handEl = document.getElementById('hand');
    handEl.innerHTML = '';
    if (player_idx === -1 || player_idx === null){
      handEl.innerText = 'No eres jugador (espectador)';
      return;
    }

    const me = state.players[player_idx];
    if (!me) { handEl.innerText = 'Esperando estado del servidor...'; return }

    me.hand.forEach((c, i) => {
      const btn = document.createElement('button');
      btn.innerText = c.value + ' (' + c.color + ')';
      btn.onclick = () => {
        ws.send(JSON.stringify({action: 'play', card_index: i}));
        log('jugado: ' + c.value + ' ' + c.color + ' (índice ' + i + ')');
      };
      const wrap = document.createElement('span');
      wrap.appendChild(btn);
      handEl.appendChild(wrap);
    });

    // scoreboard: conteo por color y puntaje parcial calculado en el cliente
    const scoreboardEl = document.getElementById('scoreboard');
    scoreboardEl.innerHTML = '';
    const colors = ['red','yellow','green','blue','purple','black'];
    state.players.forEach((p, idx) => {
      const row = document.createElement('div');
      row.innerHTML = `<strong>${p.name}</strong> `;
      const counts = {};
      colors.forEach(c => counts[c] = {number:0, score:0});
      p.captured.forEach(card => {
        counts[card.color].number += 1;
        counts[card.color].score += card.value;
      });
      const parts = colors.map(c => `${c}: ${counts[c].number} (${counts[c].score})`);
      row.innerHTML += parts.join(' | ');
      scoreboardEl.appendChild(row);
    });
  }

  ws.addEventListener('open', ()=>{
    log('Conectado al servidor');
  });

  ws.addEventListener('message', (ev)=>{
    try{
      const msg = JSON.parse(ev.data);
      if (msg.type === 'hello'){
        player_idx = msg.player_idx;
        document.getElementById('me').innerText = 'Eres: ' + (player_idx >= 0 ? ('Jugador ' + (player_idx+1)) : 'Espectador');
      } else if (msg.type === 'state'){
        renderState(msg.state);
      } else if (msg.type === 'error'){
        log('Error: ' + msg.message);
      } else if (msg.type === 'winner'){
        log('Ganador: ' + JSON.stringify(msg.winner));
      }
    } catch(e){
      console.error(e);
      log('Mensaje no JSON: ' + ev.data);
    }
  });

  document.getElementById('newGame').addEventListener('click', ()=>{
    ws.send(JSON.stringify({action: 'new_game'}));
    log('Solicitud de nueva partida enviada');
  });

  document.getElementById('whoWon').addEventListener('click', ()=>{
    ws.send(JSON.stringify({action: 'who_won'}));
    log('Solicitud de ganador enviada');
  });

})();