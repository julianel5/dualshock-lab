# DualShock Lab

Aplicación de Windows para ajustar la iluminación y probar mandos DualShock 4 y compatibles por USB o Bluetooth.

## Cómo abrirla

1. Instala Python 3.10 o posterior con Tkinter.
2. Clona o descarga el código y abre `Abrir Luz del mando.cmd`. También puedes ejecutar `python "Luz del mando.pyw"` en la carpeta del proyecto.
3. Conecta el mando. Si no aparece, pulsa **Actualizar**.

## Funciones

- **Iluminación:** color RGB, brillo, presets y apagado. Al aplicar un ajuste, la app lo guarda por mando y vuelve a enviarlo al abrirse o cuando detecta una reconexión. El mando puede mostrar su luz de fábrica hasta que DualShock Lab lo detecte.
- **Vibración:** prueba de uno o ambos motores, con intensidad ajustable y duración de 1 a 30 segundos. **Detener** interrumpe la prueba.
- **Entradas:** botones, cruceta, joysticks, gatillos y panel táctil.
- **Movimiento:** giroscopio, acelerómetro y horizonte artificial con tara.

La cabecera muestra la batería cuando el mando la reporta. Los alias y el tema se guardan localmente. La compatibilidad depende del mando y del tipo de conexión.
