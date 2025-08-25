import math
import random
import pygame
from pygame import Rect

# ------------- Config -------------
WIDTH, HEIGHT = 1000, 700
FPS = 60
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
VOWELS = set("AEIOU")
CONSONANTS = set(ALPHABET) - VOWELS

PUZZLES = [
    "HELLO WORLD",
    "PYTHON PROGRAMMING",
    "OPEN SOURCE SOFTWARE",
    "WHEEL OF FORTUNE",
    "ARTIFICIAL INTELLIGENCE",
    "DATA SCIENCE",
    "FULL STACK DEVELOPER",
    "THE QUICK BROWN FOX",
]

# Wheel wedges: values + specials
WEDGES = (
    [300, 350, 400, 450, 500, 550, 600, 650, 700, 800, 900, 1000]
    + ["BANKRUPT", "LOSE A TURN", 500, 600, 700, 800, 900, 650, 550]
)

# ------------- Helpers -------------

# ---- Responsive layout ----
def compute_layout(width, height):
    # margins & gaps
    margin = 40
    gap = 24

    # Board block height scales with window (min 160, max 260)
    board_h = max(160, min(260, int(height * 0.22)))
    board_rect = pygame.Rect(margin, margin + 60, width - 2*margin, board_h)

    # Wheel radius fits remaining vertical space and width
    remaining_h = height - (board_rect.bottom + gap + margin)
    r_by_height = max(120, int(min(remaining_h, height * 0.33)))
    r_by_width  = int((width - 2*margin) * 0.32)
    wheel_radius = max(120, min(r_by_height, r_by_width))

    wheel_center = (width // 2, board_rect.bottom + gap + wheel_radius)

    # HUD placements
    hud_score_pos = (margin, margin)
    hud_hint_pos  = (margin, height - 40)

    return {
        "board_rect": board_rect,
        "wheel_center": wheel_center,
        "wheel_radius": wheel_radius,
        "hud_score_pos": hud_score_pos,
        "hud_hint_pos": hud_hint_pos,
    }

def masked_phrase(phrase, revealed):
    out = []
    for ch in phrase:
        if ch.upper() in ALPHABET and ch.upper() not in revealed:
            out.append("_")
        else:
            out.append(ch)
    return "".join(out)

def is_phrase_solved(phrase, revealed):
    return all((c not in ALPHABET) or (c in revealed) for c in phrase)

# ------------- Game Classes -------------
class Wheel:
    def __init__(self, center, radius, wedges):
        self.center = center
        self.radius = radius
        self.wedges = wedges
        self.n = len(wedges)
        self.angle = 0.0               # radians
        self.angular_velocity = 0.0
        self.spinning = False
        # Precompute wedge angles
        self.delta = 2*math.pi / self.n

    def start_spin(self):
        if self.spinning:
            return
        # give it a strong push with some randomness
        self.angular_velocity = random.uniform(9.0, 13.0)  # rad/s initial
        self.spinning = True

    def update(self, dt):
        if not self.spinning:
            return
        # simple friction model
        friction = 2.8  # rad/s^2
        if self.angular_velocity > 0:
            self.angular_velocity = max(0.0, self.angular_velocity - friction * dt)
        self.angle = (self.angle + self.angular_velocity * dt) % (2*math.pi)
        if self.angular_velocity <= 0.02:
            self.angular_velocity = 0.0
            self.spinning = False

    def current_wedge_index(self):
        """
        Needle is at 'north' (angle = 0). Our wheel angle increases clockwise.
        Determine which wedge is under the needle.
        """
        idx = int(((2*math.pi - self.angle) % (2*math.pi)) / self.delta) % self.n
        return idx

    def draw(self, surf, font):
        cx, cy = self.center
        # Draw disk
        pygame.draw.circle(surf, (230, 230, 230), self.center, self.radius)
        # Draw wedges (lines)
        for i in range(self.n):
            ang = i * self.delta + self.angle
            x = cx + self.radius * math.sin(ang)
            y = cy - self.radius * math.cos(ang)
            pygame.draw.line(surf, (200, 200, 200), self.center, (x, y), 2)
        # Draw labels (rough)
        for i, w in enumerate(self.wedges):
            ang_mid = (i + 0.5) * self.delta + self.angle
            rx = cx + (self.radius * 0.65) * math.sin(ang_mid)
            ry = cy - (self.radius * 0.65) * math.cos(ang_mid)
            label = str(w)
            txt = font.render(label, True, (30,30,30))
            rect = txt.get_rect(center=(rx, ry))
            surf.blit(txt, rect)

        # Draw needle at top
        needle_h = 30
        pygame.draw.polygon(
            surf,
            (220, 60, 60),
            [(cx-15, cy - self.radius - 10),
             (cx+15, cy - self.radius - 10),
             (cx,    cy - self.radius - 10 - needle_h)]
        )

        # Highlight current wedge
        idx = self.current_wedge_index()
        start_ang = idx * self.delta + self.angle
        end_ang = start_ang + self.delta
        rect = pygame.Rect(cx - self.radius, cy - self.radius, self.radius*2, self.radius*2)
        pygame.draw.arc(surf, (220,60,60), rect, start_ang, end_ang, 6)

class Game:
    def __init__(self):
        # compute responsive layout once (based on WIDTH/HEIGHT)
        self.layout = compute_layout(WIDTH, HEIGHT)

        self.reset_round()

        self.score = 0
        self.message = "Press SPACE to spin."
        self.mode = "AWAIT_SPIN"   # AWAIT_SPIN, GUESS_CONSONANT, BUY_VOWEL, SOLVE, ROUND_END

        self.solve_buffer = ""

        # wheel now uses computed center/radius
        self.wheel = Wheel(
            center=self.layout["wheel_center"],
            radius=self.layout["wheel_radius"],
            wedges=WEDGES
        )

        self.guessed = set()
        self.revealed = set()
        self.last_spin_result = None  # stores wedge value (number or string)

    def reset_round(self):
        self.phrase = random.choice(PUZZLES)
        self.guessed = set()
        self.revealed = set(c for c in self.phrase if c not in ALPHABET)  # reveal spaces/punct
        self.mode = "AWAIT_SPIN"
        self.message = "Press SPACE to spin."
        self.solve_buffer = ""
        self.last_spin_result = None

    def spin(self):
        if self.mode != "AWAIT_SPIN":
            return
        self.wheel.start_spin()
        self.message = "Spinning..."
        self.mode = "SPINNING"

    def after_spin_settled(self):
        idx = self.wheel.current_wedge_index()
        result = self.wheel.wedges[idx]
        self.last_spin_result = result
        if result == "BANKRUPT":
            self.score = 0
            self.message = "BANKRUPT! Score reset. Press SPACE to spin."
            self.mode = "AWAIT_SPIN"
        elif result == "LOSE A TURN":
            self.message = "Lose a turn! Press SPACE to spin."
            self.mode = "AWAIT_SPIN"
        else:
            self.message = f"Hit ${result}. Guess a consonant."
            self.mode = "GUESS_CONSONANT"

    def guess_letter(self, ch):
        ch = ch.upper()
        if ch not in ALPHABET: 
            return
        if ch in self.guessed:
            self.message = f"You already tried {ch}. Try another."
            return

        # Enforce consonant/vowel rule by mode
        if self.mode == "GUESS_CONSONANT" and ch in VOWELS:
            self.message = "That’s a vowel. Press V to buy vowels."
            return
        if self.mode == "BUY_VOWEL" and ch in CONSONANTS:
            self.message = "That’s a consonant. Type a vowel (A, E, I, O, U)."
            return

        self.guessed.add(ch)
        occurrences = sum(1 for c in self.phrase if c == ch)
        if occurrences > 0:
            self.revealed.add(ch)
            if self.mode == "GUESS_CONSONANT":
                amount = self.last_spin_result if isinstance(self.last_spin_result, int) else 0
                self.score += amount * occurrences
                self.message = f"{occurrences} × {ch}! +${amount*occurrences}. Press S to solve, V to buy vowels, or SPACE to spin."
            else:
                # BUY_VOWEL mode: cost already taken
                self.message = f"{occurrences} × {ch}! Press S to solve or SPACE to spin."
        else:
            self.message = f"No {ch}'s. Press SPACE to spin."

        # Check solved
        if is_phrase_solved(self.phrase, self.revealed):
            self.mode = "ROUND_END"
            self.message = f"Solved! '{self.phrase}'  |  Final: ${self.score}. Press SPACE for a new round."
            return

        # Advance turn back to spinning unless still in solve mode
        if self.mode in ("GUESS_CONSONANT", "BUY_VOWEL"):
            self.mode = "AWAIT_SPIN"

    def buy_vowel(self):
        if self.mode not in ("AWAIT_SPIN", "GUESS_CONSONANT"):
            return
        if self.score < 250:
            self.message = "Not enough to buy a vowel ($250). Spin with SPACE."
            return
        self.score -= 250
        self.mode = "BUY_VOWEL"
        self.message = "Buying a vowel: type A/E/I/O/U."

    def start_solve(self):
        if self.mode in ("SPINNING", "BUY_VOWEL"):
            return
        self.mode = "SOLVE"
        self.solve_buffer = ""
        self.message = "Type your solve guess. ENTER to submit."

    def submit_solve(self):
        guess = self.solve_buffer.strip().upper()
        if guess == self.phrase:
            # reveal all
            for c in set(self.phrase):
                if c in ALPHABET:
                    self.revealed.add(c)
            self.mode = "ROUND_END"
            self.message = f"Correct! '{self.phrase}'  |  Final: ${self.score}. Press SPACE for a new round."
        else:
            self.mode = "AWAIT_SPIN"
            self.message = "Not quite. Press SPACE to spin."

    # ------------- Drawing -------------
    def draw_board(self, surf, big_font, cell_font):
        # Render masked phrase in a grid-ish board
        masked = masked_phrase(self.phrase, self.revealed)
        # Break into lines that fit
        max_cols = 18
        words = masked.split(" ")
        lines = []
        cur = ""
        for w in words:
            trial = (cur + " " + w).strip()
            if len(trial) <= max_cols:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        lines = lines[:3]  # up to 3 lines for MVP

        # Board (now uses responsive rect)
        board_rect = self.layout["board_rect"]
        pygame.draw.rect(surf, (20, 40, 60), board_rect, border_radius=12)
        pygame.draw.rect(surf, (240, 240, 240), board_rect, width=4, border_radius=12)

        # Draw lines centered
        pad = 10
        y = board_rect.y + pad
        for line in lines:
            w_surf = big_font.render(line, True, (240,240,240))
            surf.blit(w_surf, w_surf.get_rect(centerx=WIDTH//2, y=y))
            y += w_surf.get_height() + 8

        # Guessed letters row
        guessed_str = "Guessed: " + " ".join(sorted(self.guessed))
        gsurf = cell_font.render(guessed_str, True, (230,230,230))
        surf.blit(gsurf, (board_rect.x, board_rect.bottom - 28))

    def draw_hud(self, surf, ui_font, mono_font):
        score_pos = self.layout["hud_score_pos"]
        hint_pos  = self.layout["hud_hint_pos"]

        # Score
        score_txt = ui_font.render(f"Score: ${self.score}", True, (255, 255, 255))
        surf.blit(score_txt, score_pos)

        # Message
        msg_lines = []
        msg = self.message
        while len(msg) > 55:
            cut = msg.rfind(" ", 0, 55)
            if cut == -1: cut = 55
            msg_lines.append(msg[:cut])
            msg = msg[cut:].lstrip()
        msg_lines.append(msg)
        y = score_pos[1] + 40
        for line in msg_lines[:3]:
            surf.blit(ui_font.render(line, True, (230,230,230)), (score_pos[0], y))
            y += 28

        # Mode hint
        hint = "SPACE=Spin  V=Buy Vowel  S=Solve  ESC=Quit"
        surf.blit(mono_font.render(hint, True, (200,200,200)), hint_pos)

    def draw_solve_input(self, surf, ui_font):
        if self.mode != "SOLVE":
            return
        box = Rect(60, HEIGHT//2 - 40, WIDTH-120, 80)
        pygame.draw.rect(surf, (30,30,30), box, border_radius=8)
        pygame.draw.rect(surf, (220,220,220), box, width=2, border_radius=8)
        txt = ui_font.render(self.solve_buffer or "Type your solution…", True, (240,240,240))
        surf.blit(txt, (box.x + 12, box.y + 22))

# ------------- Main loop -------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Wheel of Fortune (MVP)")
    clock = pygame.time.Clock()

    # Fonts (unchanged sizes)
    big_font = pygame.font.SysFont("arial", 48, bold=True)
    ui_font  = pygame.font.SysFont("arial", 24)
    cell_font = pygame.font.SysFont("consolas", 20)
    tiny_font = pygame.font.SysFont("consolas", 16)

    game = Game()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        # ----- Events -----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

                if game.mode == "SOLVE":
                    if event.key == pygame.K_RETURN:
                        game.submit_solve()
                    elif event.key == pygame.K_BACKSPACE:
                        game.solve_buffer = game.solve_buffer[:-1]
                    else:
                        ch = event.unicode.upper()
                        if ch and ch in (ALPHABET + " ',-.!?"):
                            game.solve_buffer += ch
                    continue

                # Non-solve modes
                if event.key == pygame.K_SPACE:
                    if game.mode == "ROUND_END":
                        game.reset_round()
                    else:
                        game.spin()

                elif event.key == pygame.K_v:
                    game.buy_vowel()

                elif event.key == pygame.K_s:
                    game.start_solve()

                else:
                    # Letter input
                    ch = event.unicode.upper()
                    if ch in ALPHABET:
                        if game.mode in ("GUESS_CONSONANT", "BUY_VOWEL"):
                            game.guess_letter(ch)

        # ----- Update -----
        game.wheel.update(dt)
        if game.mode == "SPINNING" and not game.wheel.spinning:
            game.after_spin_settled()

        # ----- Draw -----
        screen.fill((12, 20, 28))
        game.draw_board(screen, big_font, cell_font)
        game.wheel.draw(screen, tiny_font)
        game.draw_hud(screen, ui_font, cell_font)
        game.draw_solve_input(screen, ui_font)

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
