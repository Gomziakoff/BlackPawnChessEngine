import pygame
import chess
import sys
from maia2 import model, inference

pygame.init()

# ---------------------------------------
# CONSTANTS
# ---------------------------------------
WIDTH, HEIGHT = 640, 720
SQ_SIZE = WIDTH // 8
FPS = 60
INFO_HEIGHT = HEIGHT - WIDTH

PROMO_SIZE = 80   # Size of promotion buttons

# UI folders (положи pawn_white.png / pawn_black.png в ui_icons/)
UI_FOLDER = "ui_icons"

# Colors (шахматная тема)
COLOR_LIGHT = (240,217,181)
COLOR_DARK = (181,136,99)
COLOR_BG = (32,32,32)
COLOR_PANEL = (50,50,50)
COLOR_GOLD = (212,175,55)
COLOR_BUTTON_LIGHT = (245,238,220)
COLOR_BUTTON_DARK = (110,70,30)
COLOR_TEXT = (255,255,255)

# ---------------------------------------
# BUTTON HELPERS
# ---------------------------------------
class Button:
    def __init__(self, rect, text="", icon=None, selected=False, font=None, pill=True):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.icon = icon  # surface or None
        self.selected = selected
        self.font = font or pygame.font.SysFont("Arial", 20)
        self.pill = pill

    def draw(self, surf):
        # background according to selected & chess theme look
        if self.selected:
            bg = COLOR_GOLD
            fg = (0,0,0)
            border = (90,60,20)
        else:
            # pick light/dark cell color depending on x position to make chessy look
            midx = self.rect.centerx
            bg = COLOR_BUTTON_LIGHT if (midx // (SQ_SIZE//2)) % 2 == 0 else COLOR_BUTTON_DARK
            fg = COLOR_TEXT
            border = (40,30,20)

        # pill (rounded rect)
        radius = self.rect.height // 2 if self.pill else 6
        pygame.draw.rect(surf, border, self.rect, border_radius=radius)  # outer border
        inner = self.rect.inflate(-4, -4)
        pygame.draw.rect(surf, bg, inner, border_radius=max(0, radius-2))

        # icon + text centered
        cx, cy = self.rect.center
        if self.icon:
            # scale icon to fit height
            ih = self.rect.height - 12
            iw = ih
            icon_s = pygame.transform.smoothscale(self.icon, (iw, ih))
            icon_x = self.rect.left + 8
            icon_y = self.rect.centery - ih//2
            surf.blit(icon_s, (icon_x, icon_y))
            text_surf = self.font.render(self.text, True, fg)
            surf.blit(text_surf, (icon_x + iw + 8, cy - text_surf.get_height()//2))
        else:
            text_surf = self.font.render(self.text, True, fg)
            surf.blit(text_surf, (cx - text_surf.get_width()//2, cy - text_surf.get_height()//2))

    def is_hover(self, pos):
        return self.rect.collidepoint(pos)

# ---------------------------------------
# MAIA 2 MOVE
# ---------------------------------------
def maia_move(board, maia2_model, prepared, elo_self=1500, elo_oppo=1500):
    fen = board.fen()
    move_probs, win_prob = inference.inference_each(
        maia2_model, prepared, fen, elo_self, elo_oppo
    )
    best_uci = max(move_probs, key=move_probs.get)
    move = chess.Move.from_uci(best_uci)

    if move not in board.legal_moves:
        for uci, _ in sorted(move_probs.items(), key=lambda x: -x[1]):
            m = chess.Move.from_uci(uci)
            if m in board.legal_moves:
                return m, win_prob
        raise ValueError("Maia не нашла легальный ход.")

    return move, win_prob

# ---------------------------------------
# LOAD PIECES & UI ICONS
# ---------------------------------------
PIECES = {}
UI_ICONS = {}
def load_pieces():
    names = ["P","R","N","B","Q","K"]
    colors = ["w","b"]
    for c in colors:
        for n in names:
            try:
                img = pygame.image.load(f"pieces/{c}{n}.png").convert_alpha()
                PIECES[c+n] = pygame.transform.smoothscale(img, (SQ_SIZE, SQ_SIZE))
            except Exception as ex:
                surf = pygame.Surface((SQ_SIZE, SQ_SIZE))
                surf.fill((200,200,200))
                PIECES[c+n] = surf

    # load UI icons (pawn icons)
    try:
        pw = pygame.image.load(f"{UI_FOLDER}/pawn_white.png").convert_alpha()
        pb = pygame.image.load(f"{UI_FOLDER}/pawn_black.png").convert_alpha()
        UI_ICONS["pawn_white"] = pw
        UI_ICONS["pawn_black"] = pb
    except Exception as ex:
        # fallback to simple circle surfaces
        s = pygame.Surface((40,40), pygame.SRCALPHA)
        pygame.draw.circle(s, (255,255,255), (20,20), 18)
        UI_ICONS["pawn_white"] = s
        s2 = pygame.Surface((40,40), pygame.SRCALPHA)
        pygame.draw.circle(s2, (0,0,0), (20,20), 18)
        UI_ICONS["pawn_black"] = s2

# ---------------------------------------
# DRAW BOARD
# ---------------------------------------
def draw_board(screen, board, dragging_piece, drag_pos, selected_square=None):
    light, dark = COLOR_LIGHT, COLOR_DARK
    for r in range(8):
        for c in range(8):
            color = light if (r+c)%2==0 else dark
            pygame.draw.rect(screen, color, pygame.Rect(c*SQ_SIZE, r*SQ_SIZE, SQ_SIZE, SQ_SIZE))

    # highlight moves
    if selected_square is not None:
        piece = board.piece_at(selected_square)
        if piece:
            for m in board.legal_moves:
                if m.from_square == selected_square:
                    r, c = 7-(m.to_square//8), m.to_square%8
                    s = pygame.Surface((SQ_SIZE,SQ_SIZE), pygame.SRCALPHA)
                    s.fill((0,255,0,80))
                    screen.blit(s, (c*SQ_SIZE, r*SQ_SIZE))

    # check highlight
    if board.is_check():
        king_square = board.king(board.turn)
        r, c = 7-(king_square//8), king_square%8
        s = pygame.Surface((SQ_SIZE,SQ_SIZE), pygame.SRCALPHA)
        s.fill((255,0,0,150))
        screen.blit(s, (c*SQ_SIZE,r*SQ_SIZE))

# ---------------------------------------
# DRAW PIECES
# ---------------------------------------
def draw_pieces(screen, board, dragging_piece, drag_pos):
    for square, piece in board.piece_map().items():
        r, c = 7-(square//8), square%8
        p = piece.symbol()
        key = ("w" if p.isupper() else "b") + p.upper()

        if dragging_piece and dragging_piece["square"] == square:
            continue

        screen.blit(PIECES[key], (c*SQ_SIZE, r*SQ_SIZE))

    if dragging_piece:
        key = dragging_piece["key"]
        screen.blit(PIECES[key], (drag_pos[0]-SQ_SIZE//2, drag_pos[1]-SQ_SIZE//2))

# ---------------------------------------
# HELPERS
# ---------------------------------------
def square_from_xy(x, y):
    col = x // SQ_SIZE
    row = 7 - (y // SQ_SIZE)
    return row*8 + col

# ---------------------------------------
# PROMOTION MENU
# ---------------------------------------
def choose_promotion(screen, color):
    options = ["Q","R","N","B"]
    buttons = []
    y = (HEIGHT // 2) - PROMO_SIZE*2
    font = pygame.font.SysFont("Arial", 28)

    for i, p in enumerate(options):
        rect = pygame.Rect(WIDTH//2 - PROMO_SIZE//2, y + i*(PROMO_SIZE+10), PROMO_SIZE, PROMO_SIZE)
        buttons.append((rect, p))

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN:
                mx,my = e.pos
                for rect, p in buttons:
                    if rect.collidepoint(mx,my):
                        return p

        # dark overlay
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,160))
        screen.blit(overlay, (0,0))

        for rect, p in buttons:
            pygame.draw.rect(screen, (220,220,220), rect, border_radius=8)
            img_key = ("w" if color == "white" else "b") + p
            if img_key in PIECES:
                icon = pygame.transform.smoothscale(PIECES[img_key], (rect.width-8, rect.height-8))
                screen.blit(icon, (rect.left+4, rect.top+4))
            else:
                screen.blit(font.render(p, True, (0,0,0)), (rect.left+rect.width//2-8, rect.top+rect.height//2-16))

        pygame.display.flip()
        pygame.time.Clock().tick(30)

# ---------------------------------------
# START MENU (with pill buttons)
# ---------------------------------------
def start_menu(screen):
    font_title = pygame.font.SysFont("Arial", 36)
    font_small = pygame.font.SysFont("Arial", 24)

    # defaults
    color_choice = "white"
    elo_choice = 1500

    # Buttons layout
    btn_w = 160
    btn_h = 56
    left = WIDTH//2 - btn_w - 12
    right = WIDTH//2 + 12

    pawn_w_icon = UI_ICONS.get("pawn_white")
    pawn_b_icon = UI_ICONS.get("pawn_black")

    btn_white = Button((left, 200, btn_w, btn_h), text="Белыми", icon=pawn_w_icon, selected=(color_choice=="white"), font=font_small)
    btn_black = Button((right, 200, btn_w, btn_h), text="Чёрными", icon=pawn_b_icon, selected=(color_choice=="black"), font=font_small)

    btn_minus = Button((left, 280, 80, 44), text="-100", icon=None, selected=False, font=font_small)
    btn_plus = Button((left+100, 280, 80, 44), text="+100", icon=None, selected=False, font=font_small)
    elo_display = Button((left, 330, btn_w*2+12, 44), text=f"ELO: {elo_choice}", icon=None, selected=False, font=font_small, pill=False)

    start_btn = Button((WIDTH//2-120, 420, 240, 64), text="Начать игру", icon=None, selected=False, font=font_small)

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN:
                mx,my = e.pos
                # color pills
                if btn_white.is_hover((mx,my)):
                    color_choice = "white"
                    btn_white.selected = True
                    btn_black.selected = False
                    btn_white.text = "Белыми"
                if btn_black.is_hover((mx,my)):
                    color_choice = "black"
                    btn_black.selected = True
                    btn_white.selected = False
                # elo +/- pills
                if btn_minus.is_hover((mx,my)):
                    elo_choice = max(1100, elo_choice - 100)
                if btn_plus.is_hover((mx,my)):
                    elo_choice = min(2000, elo_choice + 100)
                elo_display.text = f"ELO: {elo_choice}"
                # start
                if start_btn.is_hover((mx,my)):
                    return color_choice, elo_choice

        screen.fill(COLOR_BG)
        # title
        title = font_title.render("Настройки игры", True, COLOR_TEXT)
        screen.blit(title, (WIDTH//2 - title.get_width()//2, 80))

        # draw buttons
        btn_white.draw(screen)
        btn_black.draw(screen)
        btn_minus.draw(screen)
        btn_plus.draw(screen)
        elo_display.draw(screen)
        start_btn.draw(screen)

        pygame.display.flip()
        pygame.time.Clock().tick(30)

# ---------------------------------------
# GAME OVER OVERLAY
# ---------------------------------------
def game_over_overlay(screen, result_text):
    font_big = pygame.font.SysFont("Arial", 40)
    font_small = pygame.font.SysFont("Arial", 26)

    # Buttons
    btn_retry = Button((WIDTH//2 - 140, HEIGHT//2 + 40, 120, 50), text="Играть снова", icon=None, font=font_small)
    btn_new = Button((WIDTH//2 + 20, HEIGHT//2 + 40, 120, 50), text="Новая игра", icon=None, font=font_small)

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN:
                mx,my = e.pos
                if btn_retry.is_hover((mx,my)):
                    return "retry"
                if btn_new.is_hover((mx,my)):
                    return "new"

        # overlay
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,180))
        screen.blit(overlay, (0,0))

        txt = font_big.render(result_text, True, COLOR_TEXT)
        screen.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 40))

        btn_retry.draw(screen)
        btn_new.draw(screen)

        pygame.display.flip()
        pygame.time.Clock().tick(30)

# ---------------------------------------
# MAIN GAME LOOP
# ---------------------------------------
def main():
    print("Loading Maia 2 model...")
    maia2_model = model.from_pretrained(type="rapid", device="cpu")
    prepared = inference.prepare()
    print("Maia ready.\n")

    # prepare window & assets
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Play vs Maia")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Arial", 22)

    # load images
    load_pieces()

    # Start menu
    player_color, computer_elo = start_menu(screen)
    player_is_white = (player_color == "white")

    def start_new_game(reset_to_menu=False):
        nonlocal player_color, player_is_white, computer_elo, player_elo, board, win_prob
        player_elo = 1500
        board = chess.Board()
        win_prob = 0.5
        if reset_to_menu:
            # go back to menu
            player_color, computer_elo = start_menu(screen)
            player_is_white = (player_color == "white")
        # if player is black, let AI move first
        if not player_is_white:
            ai_move, w = maia_move(board, maia2_model, prepared, elo_self=computer_elo, elo_oppo=player_elo)
            if ai_move in board.legal_moves:
                board.push(ai_move)

    # initial game state
    player_elo = 1500
    elos_test = [1100,1200,1300,1400,1500,1600,1700,1800,1900,2000]
    board = chess.Board()
    win_prob = 0.5

    # if player black -> AI first
    if not player_is_white:
        ai_move, win_prob = maia_move(board, maia2_model, prepared, elo_self=computer_elo, elo_oppo=player_elo)
        board.push(ai_move)

    dragging_piece = None
    selected_square = None

    running = True
    while running:
        mx,my = pygame.mouse.get_pos()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False

            # In-game UI clicks: bottom panel buttons (difficulty)
            if e.type == pygame.MOUSEBUTTONDOWN:
                # define bottom buttons rects
                minus_rect = pygame.Rect(10, WIDTH+10, 110, 44)
                plus_rect = pygame.Rect(130, WIDTH+10, 110, 44)
                color_toggle_rect = pygame.Rect(260, WIDTH+10, 150, 44)  # optionally show current color
                if minus_rect.collidepoint((mx,my)):
                    computer_elo = max(1100, computer_elo - 100)
                if plus_rect.collidepoint((mx,my)):
                    computer_elo = min(2000, computer_elo + 100)
                # Note: color toggle here is informational only; color change before game is in menu.
                # Add reset via clicking on info area? No — game over overlay handles restart.

            # Drag start (only if player's turn)
            if e.type == pygame.MOUSEBUTTONDOWN and board.turn == player_is_white:
                if my < WIDTH:  # clicked on board area
                    square = square_from_xy(mx,my)
                    if square in board.piece_map() and board.color_at(square) == board.turn:
                        piece = board.piece_at(square)
                        key = ("w" if piece.color else "b")+piece.symbol().upper()
                        dragging_piece = {"square":square, "key":key}
                        selected_square = square

            # Drop
            if e.type == pygame.MOUSEBUTTONUP and dragging_piece:
                if my < WIDTH:
                    target = square_from_xy(mx,my)
                    move = chess.Move(dragging_piece["square"], target)

                    # Promotion?
                    piece = board.piece_at(dragging_piece["square"])
                    if piece and piece.piece_type == chess.PAWN:
                        if (piece.color and target >= 56) or (not piece.color and target <= 7):
                            promo_letter = choose_promotion(screen, "white" if piece.color else "black")
                            move = chess.Move(dragging_piece["square"], target, promotion={
                                "Q":chess.QUEEN,
                                "R":chess.ROOK,
                                "N":chess.KNIGHT,
                                "B":chess.BISHOP
                            }[promo_letter])

                    # If legal -> push
                    if move in board.legal_moves:
                        fen_before_move = board.fen()
                        board.push(move)

                        # Determine player's Elo via Maia probabilities
                        probs = []
                        for elo in elos_test:
                            p, _ = inference.inference_each(maia2_model, prepared, fen_before_move,
                                elo_self=elo, elo_oppo=computer_elo)
                            probs.append(p.get(move.uci(), 0))

                        predicted = elos_test[probs.index(max(probs))]
                        player_elo = (player_elo + predicted) / 2

                        # AI response (if game not finished)
                        if not board.is_game_over():
                            ai_move, win_prob = maia_move(
                                board, maia2_model, prepared,
                                elo_self=computer_elo, elo_oppo=player_elo
                            )
                            if ai_move in board.legal_moves:
                                board.push(ai_move)

                        # check for game over after both moves
                        if board.is_game_over():
                            # fall through to overlay handling below
                            pass

                    dragging_piece = None
                    selected_square = None
                else:
                    # dropped outside board -> cancel drag
                    dragging_piece = None
                    selected_square = None

        # DRAW
        draw_board(screen, board, dragging_piece, (mx,my), selected_square)
        draw_pieces(screen, board, dragging_piece, (mx,my))

        # INFO PANEL & in-game buttons
        pygame.draw.rect(screen, COLOR_PANEL, (0, WIDTH, WIDTH, INFO_HEIGHT))

        # Difficulty buttons as pills
        font_small = pygame.font.SysFont("Arial", 20)
        minus_btn = Button((10, WIDTH+10, 110, 44), text="Слож ↓", icon=None, font=font_small)
        plus_btn = Button((130, WIDTH+10, 110, 44), text="Слож ↑", icon=None, font=font_small)
        minus_btn.draw(screen)
        plus_btn.draw(screen)
        # current elo display pill
        elo_display = Button((260, WIDTH+10, 150, 44), text=f"ELO: {computer_elo}", icon=None, font=font_small)
        elo_display.draw(screen)

        # If you want to show color icons in panel (informational)
        pawn_icon = UI_ICONS.get("pawn_white") if player_is_white else UI_ICONS.get("pawn_black")
        color_info = Button((430, WIDTH+10, 180, 44), text=("Вы: Белые" if player_is_white else "Вы: Чёрные"), icon=pawn_icon, font=font_small)
        color_info.draw(screen)

        # textual info
        info = [
            f"Player Estimated Elo: {int(player_elo)}",
            f"Win Probability (White): {win_prob:.2f}"
        ]
        for i,t in enumerate(info):
            screen.blit(font.render(t, True, COLOR_TEXT), (10, WIDTH+60 + i*22))

        pygame.display.flip()
        clock.tick(FPS)

        # After drawing and ticking, if game over -> show overlay and handle restart/new
        if board.is_game_over():
            # determine result text relative to player
            result = board.result()  # "1-0", "0-1", "1/2-1/2"
            if result == "1-0":
                winner = "White"
            elif result == "0-1":
                winner = "Black"
            else:
                winner = None

            if winner is None:
                text = "Ничья!"
            else:
                if (winner == "White" and player_is_white) or (winner == "Black" and not player_is_white):
                    text = "Победа!"
                else:
                    text = f"Поражение!Прогнозируемый рейтинг {player_elo}"

            choice = game_over_overlay(screen, text)
            if choice == "retry":
                # restart with same settings
                start_new_game(reset_to_menu=False)
            else:
                # new game - go to menu
                start_new_game(reset_to_menu=True)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
