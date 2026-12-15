"""
main.py  -  game entry point:   python main.py
Switches between screens: "start" (start page + player count) <-> "begin" (the game)

- Starts as a normal window with minimize / maximize / close buttons.
- The middle button (Maximize) works because the window is RESIZABLE.
- F11  <->  toggle true Fullscreen (no title bar).
- Q or the close button = quit.
"""
import sys
import pygame

from board import BOARD_SIZE
from start_screen import StartScreen
from begin import BeginScreen


def _fit_rect(sw, sh, bw, bh):
    """Compute the centred rectangle that keeps the aspect ratio (letterbox)."""
    scale = min(sw / bw, sh / bh)
    w = max(1, int(bw * scale))
    h = max(1, int(bh * scale))
    x = (sw - w) // 2
    y = (sh - h) // 2
    return pygame.Rect(x, y, w, h), scale


def main():
    pygame.init()

    fullscreen = False
    # RESIZABLE so the Maximize button works instead of being greyed out
    flags = pygame.RESIZABLE
    screen = pygame.display.set_mode((BOARD_SIZE, BOARD_SIZE), flags)
    pygame.display.set_caption("Ludo")
    clock = pygame.time.Clock()

    game_surf = pygame.Surface((BOARD_SIZE, BOARD_SIZE))

    screens = {"start": StartScreen(), "begin": BeginScreen()}
    current = "start"

    while True:
        dt = clock.tick(60) / 1000.0
        sw, sh = screen.get_size()
        dest, scale = _fit_rect(sw, sh, BOARD_SIZE, BOARD_SIZE)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q:
                    pygame.quit()
                    sys.exit()

                # F11 = toggle true Fullscreen
                if event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    if fullscreen:
                        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                    else:
                        screen = pygame.display.set_mode(
                            (BOARD_SIZE, BOARD_SIZE), pygame.RESIZABLE
                        )
                    continue

            # convert mouse coordinates
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                              pygame.MOUSEMOTION) and hasattr(event, "pos"):
                mx, my = event.pos
                if dest.collidepoint(mx, my):
                    gx = int((mx - dest.x) / scale)
                    gy = int((my - dest.y) / scale)
                    event.pos = (gx, gy)
                    event.dict["pos"] = (gx, gy)
                else:
                    if event.type != pygame.MOUSEMOTION:
                        continue
                    # mouse is in the black bars: park it off the board so nothing looks hovered
                    event.pos = (-1000, -1000)
                    event.dict["pos"] = (-1000, -1000)

            result = screens[current].handle_event(event)
            if result:
                # a screen name, or (screen name, argument) e.g. ("begin", number_of_humans)
                name, args = result if isinstance(result, tuple) else (result, ())
                if isinstance(args, int):
                    args = (args,)
                current = name
                enter = getattr(screens[current], "on_enter", None)
                if enter:
                    enter(*args)

        # advance animations / game logic
        update = getattr(screens[current], "update", None)
        if update:
            update(dt)

        # draw the game onto the virtual surface
        screens[current].draw(game_surf)

        # show it letterboxed (black background) in window or fullscreen
        screen.fill((0, 0, 0))
        scaled = pygame.transform.smoothscale(game_surf, (dest.w, dest.h))
        screen.blit(scaled, dest.topleft)

        pygame.display.flip()


if __name__ == "__main__":
    main()
