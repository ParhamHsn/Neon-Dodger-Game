import math
import random
import sys
from enum import Enum, auto

import pygame

# ---------- Config ----------
WIDTH, HEIGHT = 900, 600
FPS = 60

PLAYER_SPEED = 7
PLAYER_SIZE = 28

ENEMY_MIN_SPEED = 2.2
ENEMY_MAX_SPEED = 6.4
ENEMY_BASE_SPAWN_MS = 700
ENEMY_MIN_SPAWN_MS = 260

STAR_COUNT = 160

BG_TOP = (4, 8, 20)
BG_BOTTOM = (10, 4, 35)
COLOR_PLAYER = (80, 230, 255)
COLOR_PLAYER_GLOW = (20, 160, 220)
COLOR_ENEMY = (255, 80, 130)
COLOR_ENEMY_GLOW = (255, 40, 90)
COLOR_TEXT = (225, 235, 245)
COLOR_TEXT_FADED = (150, 170, 210)


class GameMode(Enum):
    MENU = auto()
    PLAYING = auto()
    PAUSED = auto()
    GAME_OVER = auto()


# ---------- Init ----------
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Neon Dodger")
clock = pygame.time.Clock()
font_small = pygame.font.SysFont("consolas", 20)
font = pygame.font.SysFont("consolas", 24)
big_font = pygame.font.SysFont("consolas", 52)


# ---------- Helpers ----------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def make_star(layer):
    speed = random.randint(1, 3) * (1 + layer * 0.5)
    return [random.randint(0, WIDTH), random.randint(0, HEIGHT), speed, layer]


def make_state():
    return {
        "player": pygame.Vector2(WIDTH // 2, HEIGHT - 90),
        "enemies": [],
        "spawn_timer": 0.0,
        "score": 0.0,
        "best": 0.0,
        "time": 0.0,
        "stars": [make_star(layer=random.randint(0, 2)) for _ in range(STAR_COUNT)],
        "shake_time": 0.0,
        "mode": GameMode.MENU,
        "flash": 0.0,
    }


state = make_state()


def current_spawn_ms():
    # سختی بازی با افزایش امتیاز بیشتر می‌شود
    # بین ENEMY_BASE_SPAWN_MS و ENEMY_MIN_SPAWN_MS اینترپوله می‌کنیم
    t = clamp(state["score"] / 150.0, 0.0, 1.0)
    return ENEMY_BASE_SPAWN_MS * (1 - t) + ENEMY_MIN_SPAWN_MS * t


def spawn_enemy():
    lane_count = 7
    lane_width = WIDTH // lane_count
    lane = random.randint(0, lane_count - 1)
    x = lane_width * lane + lane_width // 2
    size = random.randint(18, 32)

    # سرعت دشمن وابسته به سختی
    difficulty = clamp(0.6 + state["score"] / 200.0, 0.6, 2.2)
    speed = random.uniform(ENEMY_MIN_SPEED, ENEMY_MAX_SPEED) * difficulty

    return {
        "pos": pygame.Vector2(x, -size),
        "size": size,
        "speed": speed,
        "wobble": random.uniform(0.012, 0.035),
        "phase": random.uniform(0, math.pi * 2),
        "spin": random.uniform(-0.05, 0.05),
        "angle": 0.0,
    }


def player_rect():
    p = state["player"]
    return pygame.Rect(
        int(p.x - PLAYER_SIZE // 2),
        int(p.y - PLAYER_SIZE // 2),
        PLAYER_SIZE,
        PLAYER_SIZE,
    )


def enemy_rect(e):
    p = e["pos"]
    s = e["size"]
    return pygame.Rect(int(p.x - s // 2), int(p.y - s // 2), s, s)


def start_run():
    best = state["best"]
    fresh = make_state()
    fresh["best"] = best
    fresh["mode"] = GameMode.PLAYING
    return fresh


def screen_shake_intensity():
    return 12.0 if state["shake_time"] > 0 else 0.0


def apply_screen_shake():
    if state["shake_time"] <= 0:
        return 0, 0
    dx = random.uniform(-1, 1) * screen_shake_intensity()
    dy = random.uniform(-1, 1) * screen_shake_intensity()
    return int(dx), int(dy)


def draw_vertical_gradient(surface, top_color, bottom_color):
    h = surface.get_height()
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(top_color[0] * (1 - t) + bottom_color[0] * t)
        g = int(top_color[1] * (1 - t) + bottom_color[1] * t)
        b = int(top_color[2] * (1 - t) + bottom_color[2] * t)
        pygame.draw.line(surface, (r, g, b), (0, y), (surface.get_width(), y))


bg_surface = pygame.Surface((WIDTH, HEIGHT))
draw_vertical_gradient(bg_surface, BG_TOP, BG_BOTTOM)


def update_stars(dt):
    for star in state["stars"]:
        star[1] += star[2] * dt * 60
        if star[1] > HEIGHT:
            star[0] = random.randint(0, WIDTH)
            star[1] = -5
        star[0] += (star[3] - 1) * 0.25
        if star[0] < 0:
            star[0] += WIDTH
        elif star[0] > WIDTH:
            star[0] -= WIDTH


def draw_stars(surface):
    for x, y, speed, layer in state["stars"]:
        radius = 1 + layer
        col = (40 + layer * 25, 70 + layer * 15, 130 + layer * 10)
        pygame.draw.circle(surface, col, (int(x), int(y)), radius)


def draw_player(surface, t):
    rect = player_rect()
    # Glow
    glow = pygame.Surface((rect.width * 3, rect.height * 3), pygame.SRCALPHA)
    glow_color = (*COLOR_PLAYER_GLOW, 90)
    for i in range(3, 0, -1):
        pygame.draw.rect(
            glow,
            (*glow_color[:3], int(glow_color[3] * (i / 3))),
            pygame.Rect(
                (glow.get_width() - rect.width) // 2 - i * 2,
                (glow.get_height() - rect.height) // 2 - i * 2,
                rect.width + i * 4,
                rect.height + i * 4,
            ),
            border_radius=12,
        )
    surface.blit(
        glow,
        (rect.centerx - glow.get_width() // 2, rect.centery - glow.get_height() // 2),
    )

    # Core
    pulse = 1 + math.sin(t * 8) * 0.08
    core_rect = rect.inflate(-4, -4)
    core_rect.width = int(core_rect.width * pulse)
    core_rect.height = int(core_rect.height * (2 - pulse))
    core_rect.center = rect.center
    pygame.draw.rect(surface, COLOR_PLAYER, core_rect, border_radius=8)


def draw_enemy(surface, e):
    rect = enemy_rect(e)
    enemy_surf = pygame.Surface((rect.width * 2, rect.height * 2), pygame.SRCALPHA)
    base_rect = pygame.Rect(
        rect.width // 2,
        rect.height // 2,
        rect.width,
        rect.height,
    )
    pygame.draw.rect(
        enemy_surf,
        (*COLOR_ENEMY_GLOW, 120),
        base_rect.inflate(10, 10),
        border_radius=14,
    )
    pygame.draw.rect(
        enemy_surf,
        COLOR_ENEMY,
        base_rect,
        border_radius=10,
    )

    rotated = pygame.transform.rotozoom(enemy_surf, math.degrees(e["angle"]), 1.0)
    surface.blit(
        rotated,
        (rect.centerx - rotated.get_width() // 2, rect.centery - rotated.get_height() // 2),
    )


def draw_centered_text(surface, text, font_obj, color, y):
    surf = font_obj.render(text, True, color)
    surface.blit(surf, (WIDTH // 2 - surf.get_width() // 2, int(y)))


def handle_input_playing(keys, dt):
    move = pygame.Vector2(0, 0)
    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        move.x -= 1
    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
        move.x += 1
    if keys[pygame.K_UP] or keys[pygame.K_w]:
        move.y -= 1
    if keys[pygame.K_DOWN] or keys[pygame.K_s]:
        move.y += 1

    if move.length_squared() > 0:
        move = move.normalize() * PLAYER_SPEED
    state["player"] += move
    state["player"].x = clamp(state["player"].x, 26, WIDTH - 26)
    state["player"].y = clamp(state["player"].y, 40, HEIGHT - 40)


def update_enemies(dt):
    for e in state["enemies"]:
        e["phase"] += e["wobble"]
        e["pos"].y += e["speed"]
        e["pos"].x += math.sin(e["phase"]) * 0.9
        e["angle"] += e["spin"]
    state["enemies"] = [e for e in state["enemies"] if e["pos"].y < HEIGHT + 80]


def check_collisions():
    pr = player_rect()
    for e in state["enemies"]:
        if pr.colliderect(enemy_rect(e)):
            state["mode"] = GameMode.GAME_OVER
            state["shake_time"] = 0.25
            state["flash"] = 1.0
            return


def update_score(dt):
    state["score"] += dt * 12.0
    if state["score"] > state["best"]:
        state["best"] = state["score"]


def draw_hud(surface):
    score_text = font.render(f"Score: {state['score']:.1f}", True, COLOR_TEXT)
    best_text = font.render(f"Best: {state['best']:.1f}", True, COLOR_TEXT_FADED)
    time_text = font_small.render(f"Time: {state['time']:.1f}s", True, COLOR_TEXT_FADED)

    surface.blit(score_text, (20, 14))
    surface.blit(best_text, (20, 40))
    surface.blit(time_text, (20, 64))

    if state["mode"] == GameMode.PAUSED:
        draw_centered_text(surface, "PAUSED", big_font, (240, 220, 255), HEIGHT // 2 - 60)
        draw_centered_text(
            surface,
            "Press P to resume",
            font,
            COLOR_TEXT,
            HEIGHT // 2 + 4,
        )


def draw_menu(surface, t):
    title_pulse = 1 + math.sin(t * 2.6) * 0.06
    title_text = "NEON DODGER"
    title_surf = big_font.render(title_text, True, COLOR_TEXT)
    title_surf = pygame.transform.rotozoom(title_surf, 0, title_pulse)
    surface.blit(
        title_surf,
        (WIDTH // 2 - title_surf.get_width() // 2, HEIGHT // 2 - 140),
    )

    draw_centered_text(surface, "Move: WASD / Arrows", font, COLOR_TEXT, HEIGHT // 2 - 20)
    draw_centered_text(surface, "Pause: P", font, COLOR_TEXT_FADED, HEIGHT // 2 + 10)
    draw_centered_text(surface, "Press SPACE or ENTER to start", font, COLOR_TEXT, HEIGHT // 2 + 70)

    if state["best"] > 0:
        draw_centered_text(
            surface,
            f"Best score: {state['best']:.1f}",
            font_small,
            COLOR_TEXT_FADED,
            HEIGHT // 2 + 120,
        )


def draw_game_over(surface, t):
    draw_centered_text(surface, "GAME OVER", big_font, (255, 210, 220), HEIGHT // 2 - 80)
    draw_centered_text(
        surface,
        f"Score: {state['score']:.1f}",
        font,
        COLOR_TEXT,
        HEIGHT // 2 - 10,
    )
    draw_centered_text(
        surface,
        f"Best: {state['best']:.1f}",
        font_small,
        COLOR_TEXT_FADED,
        HEIGHT // 2 + 20,
    )

    hint_color = (
        210 + int(math.sin(t * 5) * 20),
        225,
        255,
    )
    draw_centered_text(
        surface,
        "Press R to restart or ESC for menu",
        font,
        hint_color,
        HEIGHT // 2 + 80,
    )


# ---------- Game Loop ----------
while True:
    dt = clock.tick(FPS) / 1000.0
    state["time"] += dt
    if state["shake_time"] > 0:
        state["shake_time"] -= dt
    if state["flash"] > 0:
        state["flash"] = max(0.0, state["flash"] - dt * 3.5)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if state["mode"] == GameMode.PLAYING:
                    state["mode"] = GameMode.MENU
                elif state["mode"] == GameMode.MENU:
                    pygame.quit()
                    sys.exit()
                elif state["mode"] == GameMode.GAME_OVER:
                    state["mode"] = GameMode.MENU
            elif event.key == pygame.K_p and state["mode"] in (GameMode.PLAYING, GameMode.PAUSED):
                state["mode"] = GameMode.PAUSED if state["mode"] == GameMode.PLAYING else GameMode.PLAYING
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                if state["mode"] == GameMode.MENU:
                    state = start_run()
            elif event.key == pygame.K_r and state["mode"] == GameMode.GAME_OVER:
                state = start_run()

    keys = pygame.key.get_pressed()

    if state["mode"] == GameMode.PLAYING:
        handle_input_playing(keys, dt)

        state["spawn_timer"] += dt * 1000.0
        threshold = current_spawn_ms()
        while state["spawn_timer"] >= threshold:
            state["spawn_timer"] -= threshold
            state["enemies"].append(spawn_enemy())
            threshold = current_spawn_ms()

        update_enemies(dt)
        check_collisions()
        update_score(dt)

    update_stars(dt)

    # ---------- Draw ----------
    screen.blit(bg_surface, (0, 0))
    draw_stars(screen)

    offset_x, offset_y = apply_screen_shake()
    world_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

    if state["mode"] in (GameMode.PLAYING, GameMode.PAUSED, GameMode.GAME_OVER):
        draw_player(world_surface, state["time"])
        for e in state["enemies"]:
            draw_enemy(world_surface, e)

    screen.blit(world_surface, (offset_x, offset_y))

    if state["mode"] == GameMode.MENU:
        draw_menu(screen, state["time"])
    elif state["mode"] in (GameMode.PLAYING, GameMode.PAUSED):
        draw_hud(screen)
    elif state["mode"] == GameMode.GAME_OVER:
        draw_hud(screen)
        draw_game_over(screen, state["time"])

    if state["flash"] > 0:
        alpha = int(180 * state["flash"])
        flash_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        flash_surf.fill((255, 255, 255, alpha))
        screen.blit(flash_surf, (0, 0))

    pygame.display.flip()
