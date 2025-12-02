"""Automate repeated Nexus/Vortex manual downloads via PyAutoGUI."""

from __future__ import annotations

import argparse
import os
import sys
import time
import threading
from typing import Callable, Dict, Optional, Tuple

import pyautogui
from pyautogui import ImageNotFoundException

try:
    import keyboard
except ImportError:  # pragma: no cover - optional dependency
    keyboard = None

try:
    import pygetwindow as gw
except ImportError:  # pragma: no cover - optional dependency
    gw = None

# Fail-safe: throw an exception if the mouse hits the top-left corner.
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

IMAGES: Dict[str, str] = {
    "manual": "download_manually.png",  # Vortex button inside the app
    "slow": "slow_download.png",        # Slow download button on Nexus
    "open": "open_vortex.png",          # Browser security prompt
}

STOP_KEY_DEFAULT = "f"
DEFAULT_BROWSER_HINT = "edge"

IMAGE_DESCRIPTIONS: Dict[str, str] = {
    "manual": "Botón 'Download manually' dentro de Vortex",
    "slow": "Botón 'Slow download' en el navegador de NexusMods",
    "open": "Alerta del navegador con el botón 'Open'",
}


def wait_for_enter(prompt: str) -> None:
    """Pause execution until the user presses Enter."""

    input(prompt)


def capture_reference_image(image_key: str) -> None:
    """Guide the user to capture a screenshot for the requested UI element."""

    description = IMAGE_DESCRIPTIONS.get(image_key, image_key)
    destination = IMAGES[image_key]
    print("----------------------------------------")
    print(f"Capturando referencia para: {description}")
    print("Coloca la ventana en pantalla completa para evitar errores de escala.")
    wait_for_enter("Ajusta la vista y presiona Enter para iniciar la captura...")

    while True:
        wait_for_enter("Mueve el mouse a la ESQUINA SUPERIOR IZQUIERDA del botón y presiona Enter...")
        top_left = pyautogui.position()
        wait_for_enter("Mueve el mouse a la ESQUINA INFERIOR DERECHA del botón y presiona Enter...")
        bottom_right = pyautogui.position()

        left = min(top_left.x, bottom_right.x)
        top = min(top_left.y, bottom_right.y)
        width = abs(bottom_right.x - top_left.x)
        height = abs(bottom_right.y - top_left.y)

        if width < 10 or height < 10:
            print("La selección es muy pequeña. Intenta de nuevo.")
            continue

        screenshot = pyautogui.screenshot(region=(left, top, width, height))
        screenshot.save(destination)
        print(f"Imagen guardada en '{destination}'.")
        break


def capture_missing_images(missing_keys: Tuple[str, ...]) -> None:
    """Iterate through each missing key and capture it interactively."""

    print("No se encontraron todas las imágenes de referencia. Se capturarán automáticamente.")
    for key in missing_keys:
        capture_reference_image(key)


def validate_image_assets(images: Dict[str, str]) -> None:
    """Ensure all template screenshots exist before starting automation."""

    missing_keys = tuple(key for key, path in images.items() if not os.path.exists(path))
    if missing_keys:
        capture_missing_images(missing_keys)

    remaining = [path for path in images.values() if not os.path.exists(path)]
    if remaining:
        print("Error: no fue posible crear todas las capturas de referencia:")
        for path in remaining:
            print(f" - {path}")
        sys.exit(1)


def wait_with_abort(duration: float, stop_event: threading.Event, step: float = 0.5) -> bool:
    """Sleep in small chunks so we can stop quickly when requested."""

    deadline = time.time() + duration
    while time.time() < deadline:
        if stop_event.is_set():
            return False
        time.sleep(min(step, deadline - time.time()))
    return True


def get_browser_windows(browser_hint: str) -> Dict[int, "Window"]:
    """Return windows whose title contains the provided hint."""

    hint = browser_hint.strip().lower()
    results: Dict[int, "Window"] = {}
    if not hint or gw is None:
        return results
    try:
        windows = gw.getAllWindows()
    except Exception:
        return results
    for window in windows:
        title = (window.title or "").lower()
        handle = getattr(window, "_hWnd", None)
        if not title or hint not in title or handle is None:
            continue
        results[handle] = window
    return results


def log_windows(label: str, windows: Dict[int, "Window"]) -> None:
    if not windows:
        print(f"{label}: 0 ventanas detectadas con el filtro actual.")
        return
    titles = ", ".join(f"[{handle}] {window.title or '(sin título)'}" for handle, window in windows.items())
    print(f"{label}: {len(windows)} ventana(s) -> {titles}")


def focus_window(window: "Window") -> None:
    try:
        window.activate()
    except Exception:
        try:
            window.minimize()
            time.sleep(0.1)
            window.maximize()
        except Exception:
            pass


def close_window_forcefully(window: "Window", browser_hint: str) -> bool:
    """Try multiple strategies to close a browser window."""

    title = window.title or "(sin título)"
    handle = getattr(window, "_hWnd", None)
    # First attempt the native close call
    try:
        window.close()
        time.sleep(0.15)
    except Exception as exc:
        print(f"No se pudo cerrar '{title}' usando la API de ventana: {exc}")

    # Fallback: focus the window and send ALT+F4
    try:
        focus_window(window)
        current_active = None
        try:
            active = gw.getActiveWindow()
            current_active = getattr(active, "_hWnd", None)
        except Exception:
            current_active = None
        if handle is not None and current_active != handle:
            print(f"Se esperaba que '{title}' estuviera activo, pero no lo está. Se omite ALT+F4 para evitar cerrar otra ventana.")
        else:
            pyautogui.hotkey("alt", "f4")
            time.sleep(0.4)
    except Exception as exc:
        print(f"Error enviando ALT+F4 a '{title}': {exc}")
        return False

    if handle is None:
        return True
    remaining = get_browser_windows(browser_hint)
    still_open = handle in remaining
    if still_open:
        print(f"Advertencia: '{title}' sigue abierto después de intentar cerrarlo.")
    return not still_open


def close_browser_windows(browser_hint: str, keep_active: bool) -> None:
    """Close browser windows matching the filter, optionally keeping the active one."""

    if gw is None:
        return

    windows = get_browser_windows(browser_hint)
    if not windows:
        print("No se detectaron ventanas del navegador para cerrar.")
        return

    active_handle = None
    if keep_active:
        try:
            active_window = gw.getActiveWindow()
            active_handle = getattr(active_window, "_hWnd", None)
        except Exception:
            active_handle = None

    closed = 0
    for handle, window in windows.items():
        if keep_active and handle == active_handle:
            continue
        if close_window_forcefully(window, browser_hint):
            closed += 1

    if keep_active and active_handle in windows:
        focus_window(windows[active_handle])

    if closed:
        if keep_active:
            print(f"Cerradas {closed} ventana(s) antiguas; se mantiene la ventana activa.")
        else:
            print(f"Cerradas {closed} ventana(s) del navegador.")
    else:
        print("No se pudo cerrar ninguna ventana; verifica el filtro --browser-title.")


def locate_on_screen(
    image_path: str,
    *,
    confidence: float = 0.85,
    timeout: float = 8.0,
    interval: float = 0.5,
    on_retry: Optional[Callable[[], None]] = None,
    stop_event: Optional[threading.Event] = None,
) -> Optional[Tuple[int, int]]:
    """Try to find an image on the screen with optional retry hook."""

    deadline = time.time() + timeout
    while time.time() < deadline:
        if stop_event and stop_event.is_set():
            return None
        try:
            location = pyautogui.locateCenterOnScreen(image_path, confidence=confidence)
        except ImageNotFoundException:
            location = None
        if location:
            return location
        if on_retry:
            on_retry()
        time.sleep(interval)
    return None


def click_image(*, stop_event: Optional[threading.Event] = None, **kwargs) -> bool:
    """Locate an image and click it if found."""

    target = locate_on_screen(stop_event=stop_event, **kwargs)
    if not target:
        return False
    pyautogui.moveTo(target)
    pyautogui.click()
    return True


def automate_downloads(
    iterations: int,
    *,
    pre_browser_wait: float,
    slow_delay: float,
    cycle_pause: float,
    stop_event: threading.Event,
    browser_hint: str,
) -> None:
    """Run the full automation workflow for the requested iterations."""

    validate_image_assets(IMAGES)
    print(f"Starting automation for {iterations} iterations.")

    for idx in range(iterations):
        if stop_event.is_set():
            print("Detención solicitada. Finalizando bucle principal.")
            break
        prefix = f"[{idx + 1}/{iterations}]"
        print(f"{prefix} Looking for 'Download manually' inside Vortex...")
        if not click_image(image_path=IMAGES["manual"], timeout=6.0, stop_event=stop_event):
            print(f"{prefix} Could not find Vortex button. Skipping this round.")
            continue

        if not wait_with_abort(pre_browser_wait, stop_event):
            break

        print(f"{prefix} Searching for 'Slow download' in the browser window...")

        def scroll_down() -> None:
            pyautogui.scroll(-600)
            time.sleep(0.1)
        existing_windows = get_browser_windows(browser_hint)
        log_windows(f"{prefix} Ventanas detectadas antes del clic", existing_windows)
        if not click_image(
            image_path=IMAGES["slow"],
            timeout=10.0,
            on_retry=scroll_down,
            stop_event=stop_event,
        ):
            print(f"{prefix} Slow download button not found. Skipping.")
            continue

        wait_time = slow_delay + 1.0  # tiny buffer after the site countdown
        print(f"{prefix} Waiting {wait_time:.0f}s for the countdown...")
        if not wait_with_abort(wait_time, stop_event):
            break

        print(f"{prefix} Cerrando otras ventanas del navegador y dejando solo la actual...")
        close_browser_windows(browser_hint, keep_active=True)
        print(f"{prefix} Checking for browser security prompt...")
        if click_image(image_path=IMAGES["open"], timeout=10.0, stop_event=stop_event):
            print(f"{prefix} Clicked 'Open' to hand off the download to Vortex.")
        else:
            print(f"{prefix} Did not find the 'Open' prompt (maybe auto-approved).")

        print(f"{prefix} Cerrando todas las ventanas del navegador para preparar el siguiente ciclo...")
        close_browser_windows(browser_hint, keep_active=False)

        print(f"{prefix} Cycle complete. Cooling down for {cycle_pause}s.\n")
        if not wait_with_abort(cycle_pause, stop_event):
            break

    print("Automation finished.")


def countdown(seconds: float, stop_event: threading.Event) -> bool:
    """Give the operator time to focus the target window before automation starts."""

    for remaining in range(int(seconds), 0, -1):
        if stop_event.is_set():
            print("Cuenta regresiva cancelada por el usuario.")
            return False
        sys.stdout.write(f"Starting in {remaining} seconds...\r")
        sys.stdout.flush()
        time.sleep(1)
    print("Starting now!       ")
    return True


def register_stop_hotkey(stop_event: threading.Event, key: str) -> Optional[int]:
    """Register a global hotkey that sets the stop event."""

    if keyboard is None:
        print("El módulo 'keyboard' no está disponible; la tecla de parada no funcionará.")
        return None
    print(f"Presiona '{key}' en cualquier momento para detener el script.")
    return keyboard.add_hotkey(key, stop_event.set)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--iterations", type=int, default=300, help="Number of cycles to run.")
    parser.add_argument("--pre-browser-wait", type=float, default=4.0, help="Seconds to wait after Vortex click before looking at the browser.")
    parser.add_argument("--slow-delay", type=float, default=7.0, help="Expected countdown (seconds) before the Open prompt appears.")
    parser.add_argument("--cycle-pause", type=float, default=2.0, help="Cool-down seconds between cycles.")
    parser.add_argument("--start-delay", type=float, default=5.0, help="Seconds to wait before the first iteration so you can focus the right window.")
    parser.add_argument("--browser-title", type=str, default=DEFAULT_BROWSER_HINT, help="Substring used to identify browser windows to close (case-insensitive).")
    parser.add_argument("--stop-key", type=str, default=STOP_KEY_DEFAULT, help="Key that stops the automation when pressed.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    stop_event = threading.Event()
    hotkey_id = register_stop_hotkey(stop_event, args.stop_key)
    try:
        if countdown(args.start_delay, stop_event):
            automate_downloads(
                iterations=args.iterations,
                pre_browser_wait=args.pre_browser_wait,
                slow_delay=args.slow_delay,
                cycle_pause=args.cycle_pause,
                stop_event=stop_event,
                browser_hint=args.browser_title,
            )
    finally:
        if hotkey_id is not None and keyboard is not None:
            keyboard.remove_hotkey(hotkey_id)