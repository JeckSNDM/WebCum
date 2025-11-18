# app.py
from flask import Flask, Response, render_template, jsonify, request
from camera_stream import CameraManager
import json

app = Flask(__name__)
camera_manager = CameraManager()


# Загрузка конфигурации
def load_config():
    try:
        with open('config.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        # Конфиг по умолчанию если файла нет
        return {
            "cameras": [
                {
                    "name": "Тестовая камера",
                    "url": "rtsp://wowzaec2demo.streamlock.net/vod/mp4:BigBuckBunny_115k.mp4"
                }
            ],
            "server_port": 5000
        }


def init_cameras():
    """Инициализация камер из конфигурации"""
    config = load_config()

    for camera_config in config["cameras"]:
        camera_id = camera_manager.add_camera(
            camera_config["url"],
            camera_config["name"]
        )
        if camera_id:
            print(f"✅ Камера '{camera_config['name']}' добавлена (ID: {camera_id})")
        else:
            print(f"❌ Не удалось добавить камеру '{camera_config['name']}'")

    return config


@app.route('/')
def index():
    """Главная страница со всеми камерами"""
    cameras = list(camera_manager.get_all_cameras())
    return render_template('index.html', cameras=cameras)


@app.route('/video_feed/<int:camera_id>')
def video_feed(camera_id):
    """MJPEG поток для конкретной камеры"""

    def generate_frames(cam_id):
        camera = camera_manager.get_camera(cam_id)
        if not camera or not camera.running:
            return

        while True:
            frame = camera.get_frame()
            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

    camera = camera_manager.get_camera(camera_id)
    if not camera:
        return "Camera not found", 404

    return Response(generate_frames(camera_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/cameras')
def get_cameras():
    """API для получения списка камер"""
    cameras_data = []
    for camera in camera_manager.get_all_cameras():
        stats = camera.get_stats()
        cameras_data.append(stats)

    return jsonify(cameras_data)


@app.route('/api/cameras', methods=['POST'])
def add_camera():
    """API для добавления новой камеры"""
    data = request.json
    if not data or 'url' not in data:
        return jsonify({"error": "URL камеры обязателен"}), 400

    camera_url = data['url']
    camera_name = data.get('name', '')

    camera_id = camera_manager.add_camera(camera_url, camera_name)
    if camera_id:
        return jsonify({"camera_id": camera_id, "status": "added"})
    else:
        return jsonify({"error": "Не удалось добавить камеру"}), 500


if __name__ == '__main__':
    # Инициализация камер при запуске
    config = init_cameras()

    # Запуск сервера с портом из конфига
    app.run(
        host='0.0.0.0',
        port=config.get("server_port", 5000),
        debug=False,
        threaded=True
    )