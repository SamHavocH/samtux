// LD_PRELOAD helper: once the window exists, queues a fixed script of real SDL events.
#include <SDL2/SDL.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>

static SDL_Window *window;

static void push(SDL_Event e) {
    SDL_PushEvent(&e);
    SDL_Delay(5);
}

static void key(Uint32 type, SDL_Keycode sym, Uint16 mod) {
    SDL_Event e = {.key = {.type = type, .state = type == SDL_KEYDOWN, .keysym = {.sym = sym, .mod = mod}}};
    push(e);
}

static void button(Uint32 type, Uint8 which, int x, int y) {
    SDL_Event e = {.button = {.type = type, .button = which, .state = type == SDL_MOUSEBUTTONDOWN, .x = x, .y = y}};
    push(e);
}

static void motion(int x, int y, Uint32 state) {
    SDL_Event e = {.motion = {.type = SDL_MOUSEMOTION, .state = state, .x = x, .y = y}};
    push(e);
}

// sdl2-compat crashes when a text event goes through SDL_PushEvent, so a user event stands in for
// it in the queue and becomes the text event on the way out.
int SDL_PollEvent(SDL_Event *out) {
    static int (*real)(SDL_Event *);
    if (!real) real = SDL_LoadFunction(SDL_LoadObject("libSDL2-2.0.so.0"), "SDL_PollEvent");
    int got = real(out);
    if (got && out->type == SDL_USEREVENT) {
        *out = (SDL_Event) {.text = {.type = SDL_TEXTINPUT, .text = "ol\xc3\xa1"}};
    }
    return got;
}

// Clicks every button of the strip from the bottom up, leaving Claude's on.
static void click_buttons(int w) {
    for (int i = 6; i >= 0; i--) {
        int y = 6 + 46 * i + 23;
        motion(w - 24, y, 0);
        button(SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT, w - 24, y);
        button(SDL_MOUSEBUTTONUP, SDL_BUTTON_LEFT, w - 24, y);
        SDL_Delay(50);
    }
}

static void *script(void *unused) {
    (void) unused;
    SDL_Delay(1500);  // the GPU decoder needs a moment to open
    int w, h;
    SDL_GetWindowSize(window, &w, &h);
    if (getenv("INJECT_BUTTONS")) {
        click_buttons(w);
        return NULL;
    }
    motion(w / 2, h / 2, 0);
    button(SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT, w / 2, h / 2);
    motion(-50, h / 2, SDL_BUTTON_LMASK);
    button(SDL_MOUSEBUTTONUP, SDL_BUTTON_LEFT, -50, h / 2);
    motion(w / 2, h / 2, 0);
    SDL_Event wheel = {.wheel = {.type = SDL_MOUSEWHEEL, .y = -1, .preciseY = -1.0f}};
    push(wheel);
    key(SDL_KEYDOWN, SDLK_RETURN, 0);
    key(SDL_KEYUP, SDLK_RETURN, 0);
    SDL_Event text = {.type = SDL_USEREVENT};  // see SDL_PollEvent below
    push(text);
    button(SDL_MOUSEBUTTONDOWN, SDL_BUTTON_RIGHT, 5, 5);
    button(SDL_MOUSEBUTTONUP, SDL_BUTTON_RIGHT, 5, 5);
    key(SDL_KEYDOWN, SDLK_h, KMOD_LALT);
    key(SDL_KEYDOWN, SDLK_v, KMOD_LCTRL);
    key(SDL_KEYDOWN, SDLK_o, KMOD_LALT);
    key(SDL_KEYDOWN, SDLK_q, KMOD_LALT);
    return NULL;
}

SDL_Window *SDL_CreateWindow(const char *title, int x, int y, int w, int h, Uint32 flags) {
    SDL_Window *(*real)(const char *, int, int, int, int, Uint32) = SDL_LoadFunction(SDL_LoadObject("libSDL2-2.0.so.0"), "SDL_CreateWindow");
    window = real(title, x, y, w, h, flags);
    pthread_t t;
    pthread_create(&t, NULL, script, NULL);
    return window;
}
