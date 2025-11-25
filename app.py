import os
import glob
import base64
import numpy as np
from flask import Flask, request, send_file, jsonify
from PIL import Image

app = Flask(__name__)

# --- CONFIGURACIÓN: SOLO 3 CARACTERES DIFÍCILES ---
CLASES_MAPA = {
    "1_Ganar": "赢 (Ganar)",    # Yíng
    "2_Policia": "警 (Policía)",  # Jǐng
    "3_Aguila": "鹰 (Águila)"    # Yīng
}
# Convertimos a lista para poder navegar por índice (0, 1, 2)
LISTA_CLAVES = list(CLASES_MAPA.keys())
LISTA_VALORES = list(CLASES_MAPA.values())

main_html = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dataset Chino Manual</title>
<style>
    body { font-family: sans-serif; text-align: center; background-color: #f0f0f0; }
    
    /* Estilo del visualizador de letra */
    .header-container {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 20px;
        margin-bottom: 10px;
    }
    #caracter-grande { font-size: 80px; color: #d32f2f; font-weight: bold; margin: 0;}
    
    /* Canvas */
    canvas { background-color: white; border: 4px solid #333; cursor: crosshair; touch-action: none; }
    
    /* Botones */
    button { padding: 10px 20px; font-size: 16px; margin: 5px; cursor: pointer; border-radius: 5px; border: none; }
    .btn-nav { background-color: #2196F3; color: white; font-weight: bold; }
    .btn-borrar { background-color: #ff9800; color: white; }
    .btn-guardar { background-color: #4CAF50; color: white; font-weight: bold; font-size: 18px; padding: 15px 30px;}
    
    .btn-nav:disabled { background-color: #ccc; cursor: not-allowed; }

    /* Notificación flotante */
    #notificacion {
        visibility: hidden;
        min-width: 250px;
        background-color: #333;
        color: #fff;
        text-align: center;
        border-radius: 2px;
        padding: 16px;
        position: fixed;
        z-index: 1;
        left: 50%;
        bottom: 30px;
        transform: translateX(-50%);
        font-size: 17px;
    }
    #notificacion.show { visibility: visible; -webkit-animation: fadein 0.5s, fadeout 0.5s 2.5s; animation: fadein 0.5s, fadeout 0.5s 2.5s; }
    
    @-webkit-keyframes fadein { from {bottom: 0; opacity: 0;} to {bottom: 30px; opacity: 1;} }
    @keyframes fadein { from {bottom: 0; opacity: 0;} to {bottom: 30px; opacity: 1;} }
    @-webkit-keyframes fadeout { from {bottom: 30px; opacity: 1;} to {bottom: 0; opacity: 0;} }
    @keyframes fadeout { from {bottom: 30px; opacity: 1;} to {bottom: 0; opacity: 0;} }
</style>
<script src="https://ajax.googleapis.com/ajax/libs/jquery/1.7.1/jquery.min.js" type="text/javascript"></script>
<script>
    var mousePressed = false;
    var lastX, lastY;
    var ctx;
    
    // Datos desde Python
    var carpetas = """ + str(LISTA_CLAVES) + """;
    var nombres = """ + str(LISTA_VALORES) + """;
    
    // Índice actual (Empieza en 0)
    var indiceActual = 0;

    function InitThis() {
        ctx = document.getElementById('myCanvas').getContext("2d");
        ctx.lineWidth = 6; // Pincel fino para caracteres complejos
        ctx.lineJoin = "round";
        ctx.lineCap = "round";
        ctx.strokeStyle = 'black';

        // Cargar el primer caracter
        actualizarUI();

        // --- Eventos de Dibujo ---
        $('#myCanvas').mousedown(function (e) {
            mousePressed = true;
            Draw(e.pageX - $(this).offset().left, e.pageY - $(this).offset().top, false);
        });
        $('#myCanvas').mousemove(function (e) {
            if (mousePressed) {
                Draw(e.pageX - $(this).offset().left, e.pageY - $(this).offset().top, true);
            }
        });
        $('#myCanvas').mouseup(function (e) { mousePressed = false; });
        $('#myCanvas').mouseleave(function (e) { mousePressed = false; });
        
        // Soporte Touch
        var canvas = document.getElementById('myCanvas');
        canvas.addEventListener("touchstart", function (e) {
            var touch = e.touches[0];
            var mouseEvent = new MouseEvent("mousedown", { clientX: touch.clientX, clientY: touch.clientY });
            canvas.dispatchEvent(mouseEvent);
        }, false);
        canvas.addEventListener("touchmove", function (e) {
            var touch = e.touches[0];
            var mouseEvent = new MouseEvent("mousemove", { clientX: touch.clientX, clientY: touch.clientY });
            canvas.dispatchEvent(mouseEvent);
        }, false);
    }

    function Draw(x, y, isDown) {
        if (isDown) {
            ctx.beginPath();
            ctx.moveTo(lastX, lastY);
            ctx.lineTo(x, y);
            ctx.closePath();
            ctx.stroke();
        }
        lastX = x; lastY = y;
    }

    function clearArea() {
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
        ctx.fillStyle = "white";
        ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    }

    // --- LÓGICA DE NAVEGACIÓN ---
    function cambiarCaracter(direccion) {
        indiceActual += direccion;
        actualizarUI();
    }

    function actualizarUI() {
        // Limites
        if (indiceActual < 0) indiceActual = 0;
        if (indiceActual >= carpetas.length) indiceActual = carpetas.length - 1;

        // Actualizar Textos
        document.getElementById('caracter-grande').innerText = nombres[indiceActual].split(' ')[0];
        document.getElementById('lbl-nombre').innerText = nombres[indiceActual];
        
        // Controlar botones
        document.getElementById('btn-prev').disabled = (indiceActual === 0);
        document.getElementById('btn-next').disabled = (indiceActual === carpetas.length - 1);
        
        // Limpiar canvas al cambiar de letra para no mezclar
        clearArea();
    }

    // --- GUARDADO SIN RECARGAR (AJAX) ---
    function guardarImagen() {
        var canvas = document.getElementById('myCanvas');
        var dataURL = canvas.toDataURL();
        var carpeta = carpetas[indiceActual];

        // Enviar datos usando Fetch (sin recargar página)
        var formData = new FormData();
        formData.append("myImage", dataURL);
        formData.append("numero", carpeta);

        fetch('/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if(data.status === 'success') {
                mostrarNotificacion("¡Guardado! Dibuja otro...");
                clearArea(); // Limpiamos automáticamente para el siguiente
            } else {
                alert("Error al guardar");
            }
        })
        .catch(error => console.error('Error:', error));
    }

    function mostrarNotificacion(texto) {
        var x = document.getElementById("notificacion");
        x.innerText = texto;
        x.className = "show";
        setTimeout(function(){ x.className = x.className.replace("show", ""); }, 3000);
    }

</script>
</head>
<body onload="InitThis();">

    <div class="header-container">
        <button id="btn-prev" class="btn-nav" onclick="cambiarCaracter(-1)">Anterior</button>
        <div>
            <div id="caracter-grande">?</div>
            <div id="lbl-nombre" style="font-weight: bold; color: #555;">...</div>
        </div>
        <button id="btn-next" class="btn-nav" onclick="cambiarCaracter(1)">Siguiente</button>
    </div>

    <div>
        <canvas id="myCanvas" width="200" height="200"></canvas>
    </div>
    
    <br/>
    <button class="btn-borrar" onclick="clearArea()">Borrar / Limpiar</button>
    <br/><br/>
    
    <button class="btn-guardar" onclick="guardarImagen()">GUARDAR DIBUJO</button>

    <div id="notificacion">Guardado</div>

    <div class="stats">
        <hr>
        <h3>Zona de Descargas</h3>
        <p><a href="/prepare">1. Procesar Dataset (.npy)</a></p>
        <p><a href="/X.npy">2. Descargar X.npy</a> | <a href="/y.npy">3. Descargar y.npy</a></p>
    </div>

</body>
</html>
"""

@app.route("/")
def main():
    return(main_html)

@app.route('/upload', methods=['POST'])
def upload():
    try:
        img_data = request.form.get('myImage').replace("data:image/png;base64,","")
        carpeta_clase = request.form.get('numero')
        
        if not os.path.exists(carpeta_clase):
            os.makedirs(carpeta_clase)
            
        filename = os.urandom(8).hex() + ".png"
        filepath = os.path.join(carpeta_clase, filename)
        
        with open(filepath, "wb") as fh:
            fh.write(base64.b64decode(img_data))
            
        print(f"Guardado en {carpeta_clase}: {filepath}")
        return jsonify({"status": "success"}) # Respuesta JSON para JS
    except Exception as err:
        print("Error:", err)
        return jsonify({"status": "error"})

@app.route('/prepare', methods=['GET'])
def prepare_dataset():
    # Código de procesamiento (Igual que antes)
    X_data = []
    y_data = []
    
    # Recorremos SOLO las carpetas configuradas
    list_carpetas = list(CLASES_MAPA.keys())

    for label_folder in list_carpetas:
        if not os.path.exists(label_folder):
            continue
            
        filelist = glob.glob(f'{label_folder}/*.png')
        print(f"Procesando {label_folder}: {len(filelist)} imágenes.")
        
        for img_path in filelist:
            try:
                img = Image.open(img_path).convert('L')
                img = img.resize((28, 28))
                img_array = np.array(img)
                img_array = 255 - img_array # Invertir color
                
                X_data.append(img_array)
                y_data.append(label_folder)
            except Exception as e:
                print(f"Error: {e}")

    if not X_data:
        return "No hay datos."

    X = np.array(X_data)
    y = np.array(y_data)
    
    np.save('X.npy', X)
    np.save('y.npy', y)
    
    return f"Dataset Generado.<br>X: {X.shape}, y: {y.shape} <br><a href='/'>Volver</a>"

@app.route('/X.npy', methods=['GET'])
def download_X():
    return send_file('./X.npy', as_attachment=True)

@app.route('/y.npy', methods=['GET'])
def download_y():
    return send_file('./y.npy', as_attachment=True)

if __name__ == "__main__":
    for carpeta in list(CLASES_MAPA.keys()):
        if not os.path.exists(carpeta):
            os.makedirs(carpeta)
    app.run(host='0.0.0.0', port=5000, debug=True)