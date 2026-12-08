# DualShock Lab

Aplicación de Windows para ajustar la iluminación y probar mandos DualShock 4 y compatibles por USB o Bluetooth.

## Cómo abrirla

1. Instala Python 3.10 o posterior con Tkinter.
2. Clona o descarga el código y abre `Abrir Luz del mando.cmd`. También puedes ejecutar `python "Luz del mando.pyw"` en la carpeta del proyecto.
3. Conecta el mando. Si no aparece, pulsa **Actualizar**.

## Funciones

- **Iluminación:** presets, brillo y un selector con campos RGB y HEX. La luz cambia en directo. Los ajustes confirmados se guardan por mando y se restauran al abrir la app o al detectar la reconexión.
- **Vibración:** prueba de uno o ambos motores, con intensidad ajustable y duración de 1 a 30 segundos. **Detener** interrumpe la prueba.
- **Entradas:** botones, cruceta, joysticks, gatillos y panel táctil.
- **Movimiento:** giroscopio, acelerómetro y horizonte artificial con tara.

La cabecera muestra la batería cuando el mando la reporta. Los alias y el tema se guardan localmente. La compatibilidad depende del mando y del tipo de conexión.

## Restaurar la luz sin abrir la aplicación

Guarda un color y brillo en DualShock Lab. Luego abre `Restauracion automatica.cmd` y elige **A**. Windows iniciará un proceso sin ventana cuando entres en tu sesión. Al detectar un mando con un ajuste guardado, se lo enviará una vez, aunque DualShock Lab esté cerrado. Abre el mismo lanzador y elige **D** para detenerlo y quitarlo del inicio.
