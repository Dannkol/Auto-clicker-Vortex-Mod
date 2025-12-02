# Automatización de descargas Nexus/Vortex

Script en Python que automatiza los clics repetitivos necesarios para disparar descargas "Slow download" desde NexusMods y aceptar la entrega en Vortex. Utiliza PyAutoGUI para interactuar con la interfaz, detecta ventanas del navegador mediante PyGetWindow y permite detener la ejecución mediante una tecla global.

## Características
- Capta plantillas visuales de los botones críticos (Download manually, Slow download y Open) y las reutiliza en futuros ciclos.
- Controla el ritmo de ejecución mediante temporizadores configurables.
- Cierra ventanas del navegador antiguas para mantener el flujo limpio.
- Ofrece un atajo global (por defecto `F`) para frenar el script en cualquier momento.

## Requisitos
- Windows (el flujo depende de ventanas Edge/Chrome y del manejador de ventanas Win32).
- Python 3.9 o superior.
- Pantalla sin escalado extraño; idealmente 100 % para que las capturas coincidan.
- Dependencias listadas en `requierements.txt` (PyAutoGUI, Pillow, OpenCV, PyGetWindow y Keyboard). Los módulos `keyboard` y `pygetwindow` son opcionales, pero sin ellos se pierden la tecla de parada y el cierre automático de ventanas.

## Instalación
```powershell
# 1. Crear y activar entorno (opcional pero recomendado)
python -m venv .venv
.\.venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requierements.txt
```

## Preparación de las imágenes
La primera vez que ejecutes el script validará la existencia de las capturas descritas en `IMAGES`:

1. `download_manually.png`: botón "Download manually" dentro de Vortex.
2. `slow_download.png`: botón "Slow download" de la web de NexusMods.
3. `open_vortex.png`: aviso del navegador con el botón "Open".

Si alguna falta, el script te guiará para capturarla: coloca la ventana en pantalla completa, marca la esquina superior izquierda del botón, luego la inferior derecha y se guardará la imagen resultante.

## Uso rápido
```powershell
python automate_vortex.py --iterations 50 --browser-title edge
```

Durante la cuenta regresiva inicial puedes enfocar la ventana de Vortex. Presiona la tecla configurada (por defecto `F`) para detener el proceso cuando lo necesites.

## Argumentos disponibles
| Opción | Descripción | Valor por defecto |
| --- | --- | --- |
| `-n`, `--iterations` | Número total de ciclos a ejecutar. | `300` |
| `--pre-browser-wait` | Segundos que se espera tras hacer clic en Vortex antes de interactuar con el navegador. | `4.0` |
| `--slow-delay` | Duración esperada de la cuenta regresiva en Nexus antes de que aparezca el aviso "Open". | `7.0` |
| `--cycle-pause` | Pausa entre ciclos para evitar que Vortex/Nexus se saturen. | `2.0` |
| `--start-delay` | Tiempo de gracia antes del primer clic para preparar la ventana correcta. | `5.0` |
| `--browser-title` | Subcadena que identifica las ventanas del navegador que deben controlarse (ej. `edge`, `chrome`). | `edge` |
| `--stop-key` | Tecla que detiene la automatización mediante `keyboard`. | `f` |

## Flujo de un ciclo
1. Detecta y pulsa el botón "Download manually" dentro de Vortex.
2. Espera a que el navegador reciba el foco y busca "Slow download" (desplazándose si es necesario).
3. Espera la cuenta regresiva de Nexus y cierra ventanas antiguas del navegador, manteniendo la activa.
4. Detecta el aviso de seguridad y pulsa "Open" para devolver el control a Vortex.
5. Cierra todas las ventanas del navegador y espera el tiempo de enfriamiento antes del siguiente ciclo.

## Consejos y solución de problemas
- Si el script no encuentra un botón, verifica que la ventana esté a la misma resolución/zoom que cuando tomaste la captura.
- Para navegadores distintos a Edge ajusta `--browser-title` a una cadena distintiva del título de la ventana.
- Ejecutar el script como administrador puede ser necesario si tu sistema bloquea eventos globales de teclado.
- Si `keyboard` no está disponible, instala el paquete o elimina la opción de stop global y confía en `Ctrl+C` en la terminal.
- PyAutoGUI tiene activada la seguridad de mover el ratón a la esquina superior izquierda para abortar de inmediato.

## Desarrollo y pruebas
El archivo principal es `automate_vortex.py`. No hay pruebas automatizadas debido a que la lógica depende del escritorio; cualquier contribución debería introducir abstracciones o mocks para poder cubrir la lógica que no requiere GUI real.

## Licencia
Incluye aquí la licencia de tu preferencia. Si el proyecto se mantiene privado, basta con un aviso en este mismo archivo.
