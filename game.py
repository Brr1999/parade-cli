import random
from typing import List, Dict

from card import Card
from deck import Deck
from player import Player


class Game:
    """Encapsula la lógica de Parade usada por el servidor.

    Esta implementación toma la lógica del CLI existente y la expone en métodos
    que devuelven estados serializables (dict).
    """

    COLORS = ['red', 'yellow', 'green', 'blue', 'purple', 'black']

    def __init__(self, num_players: int = 2, hand_size: int = 5, board_size: int = 7):
        self.num_players = num_players
        self.hand_size = hand_size
        self.board_size = board_size

        # Construir mazo y barajar (valores 0..4 por color, como en main.py)
        all_cards = []
        for v in range(0, 5):
            for c in self.COLORS:
                all_cards.append(Card(v, c))

        self.deck = Deck(all_cards)
        self.deck.shuffle_deck()

        # Jugadores
        self.players: List[Player] = []
        for i in range(1, num_players + 1):
            hand = self.deck.draw_card(self.hand_size)
            self.players.append(Player(f'Player {i}', hand, []))

        random.shuffle(self.players)

        # Tablero inicial
        self.board: List[Card] = self.deck.draw_card(self.board_size)
        self.finished: List[bool] = [False] * num_players

    def serialize_card(self, card: Card) -> Dict:
        return {"value": card.value, "color": card.color}

    def get_state(self) -> Dict:
        """Estado serializable del juego"""
        return {
            "board": [self.serialize_card(c) for c in self.board],
            "players": [
                {
                    "name": p.name,
                    "hand": [self.serialize_card(c) for c in p.hand],
                    "captured": [self.serialize_card(c) for c in p.cards],
                    "hand_count": len(p.hand),
                    "captured_count": len(p.cards),
                }
                for p in self.players
            ],
            "deck_count": len(self.deck.cards),
            "finished": self.finished,
        }

    def play(self, player_idx: int, hand_index: int) -> Dict:
        """El jugador juega la carta en hand_index (0-based). Devuelve el nuevo estado."""
        if player_idx < 0 or player_idx >= len(self.players):
            raise IndexError("player_idx fuera de rango")

        player = self.players[player_idx]
        if hand_index < 0 or hand_index >= len(player.hand):
            raise IndexError("hand_index fuera de rango")

        removed = player.hand.pop(hand_index)

        # Recolecta cartas del tablero según reglas (adaptadas de main.py)
        if removed.value < len(self.board):
            for i in range(len(self.board) - removed.value - 1, -1, -1):
                if self.board[i].color == removed.color or self.board[i].value <= removed.value:
                    card_get = self.board.pop(i)
                    player.cards.append(card_get)

        # Robar carta si queda en el mazo
        try:
            drawn = self.deck.draw_card()[0]
            player.hand.append(drawn)
        except IndexError:
            # Si no quedan cartas, marcar como terminado para este jugador
            self.finished[player_idx] = True

        # La carta jugada va al final del tablero
        self.board.append(removed)

        return self.get_state()

    def final_round(self, player_idx: int, first_hand_idx: int, second_hand_idx: int) -> Dict:
        """Jugada final donde el jugador escoge dos cartas de su mano para añadir a sus capturadas."""
        player = self.players[player_idx]
        # Asegurar orden de índices y que sean válidos
        picks = sorted([first_hand_idx, second_hand_idx], reverse=True)
        for idx in picks:
            if idx < 0 or idx >= len(player.hand):
                raise IndexError("hand_index fuera de rango en final_round")
            player.cards.append(player.hand.pop(idx))
        return self.get_state()

    def final_results(self) -> List[Dict]:
        """Calcula el score por jugador y color tal como en main.py"""
        colors = self.COLORS
        scoreboard = []
        for player in self.players:
            cards = {c: {"number": 0, "score": 0} for c in colors}
            for card in player.cards:
                cards[card.color]['number'] += 1
                cards[card.color]['score'] += card.value
            scoreboard.append(cards)
        return scoreboard

    def winner(self) -> Dict:
        score = self.final_results()
        # Ajuste por mayoría por color (copiado de main.py)
        for color in self.COLORS:
            maximo = -1
            id_color = -1
            for idx, player in enumerate(score):
                if player[color]['number'] > maximo:
                    maximo = player[color]['number']
                    id_color = idx
                elif player[color]['number'] == maximo and maximo > 0 and id_color != -1:
                    id_color = -1
            if id_color != -1:
                score[id_color][color]['score'] = score[id_color][color]['number']

        # Sumar totales
        totals = []
        for player in score:
            total = sum(int(color['score']) for color in player.values())
            totals.append(total)

        min_score = min(totals) if totals else 0
        winner_idx = totals.index(min_score) if totals else -1
        return {"winner_idx": winner_idx, "score": min_score, "totals": totals}
