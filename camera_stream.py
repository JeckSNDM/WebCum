# camera_stream.py
import cv2
import threading
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CameraStream:
    def __init__(self, camera_id, camera_url, camera_name=""):
        self.camera_id = camera_id
        self.camera_url = camera_url
        self.camera_name = camera_name or f"Камера {camera_id}"
        self.cap = None
        self.frame = None
        self.thread = None
        self.running = False
        self.frame_count = 0
        self.fps = 0
        self.last_frame_time = 0

    def start(self):
        try:
            self.cap = cv2.VideoCapture(self.camera_url)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if not self.cap.isOpened():
                logger.error(f"Не удалось подключиться к камере {self.camera_name}")
                return False

            # Проверка первого кадра
            ret, test_frame = self.cap.read()
            if not ret:
                logger.error(f"Не удалось получить кадр от {self.camera_name}")
                return False

            self.running = True
            self.thread = threading.Thread(target=self._update_frame)
            self.thread.daemon = True
            self.thread.start()

            logger.info(f"Камера {self.camera_name} запущена")
            return True

        except Exception as e:
            logger.error(f"Ошибка запуска {self.camera_name}: {str(e)}")
            return False

    def _update_frame(self):
        fps_calc_time = time.time()

        while self.running:
            try:
                ret, frame = self.cap.read()

                if ret and frame is not None:
                    self.frame_count += 1
                    current_time = time.time()

                    # Расчет FPS
                    if current_time - fps_calc_time >= 1.0:
                        self.fps = self.frame_count
                        self.frame_count = 0
                        fps_calc_time = current_time

                    # Обработка кадра
                    frame = self._process_frame(frame)

                    # Кодирование в JPEG
                    ret, jpeg = cv2.imencode('.jpg', frame, [
                        cv2.IMWRITE_JPEG_QUALITY, 80
                    ])

                    if ret:
                        self.frame = jpeg.tobytes()
                        self.last_frame_time = current_time
                else:
                    time.sleep(0.1)

            except Exception as e:
                logger.error(f"Ошибка в потоке {self.camera_name}: {str(e)}")
                time.sleep(0.1)

    def _process_frame(self, frame):
        """Обработка кадра"""
        # Изменение размера если нужно
        height, width = frame.shape[:2]
        if width > 1280:
            scale = 1280 / width
            new_width = 1280
            new_height = int(height * scale)
            frame = cv2.resize(frame, (new_width, new_height))

        # Добавление информации на кадр
        cv2.putText(frame, f"{self.camera_name} | FPS: {self.fps}",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, time.strftime("%H:%M:%S"),
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        return frame

    def get_frame(self):
        return self.frame

    def get_stats(self):
        return {
            'camera_id': self.camera_id,
            'camera_name': self.camera_name,
            'fps': self.fps,
            'last_frame_time': self.last_frame_time,
            'is_running': self.running,
            'frame_size': len(self.frame) if self.frame else 0
        }

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5.0)
        if self.cap:
            self.cap.release()
        logger.info(f"Камера {self.camera_name} остановлена")


class CameraManager:
    """Менеджер для управления несколькими камерами"""

    def __init__(self):
        self.cameras = {}
        self.next_camera_id = 1

    def add_camera(self, camera_url, camera_name=""):
        """Добавление новой камеры"""
        camera_id = self.next_camera_id
        camera = CameraStream(camera_id, camera_url, camera_name)

        if camera.start():
            self.cameras[camera_id] = camera
            self.next_camera_id += 1
            return camera_id
        else:
            return None

    def remove_camera(self, camera_id):
        """Удаление камеры"""
        if camera_id in self.cameras:
            self.cameras[camera_id].stop()
            del self.cameras[camera_id]
            return True
        return False

    def get_camera(self, camera_id):
        """Получение камеры по ID"""
        return self.cameras.get(camera_id)

    def get_all_cameras(self):
        """Получение всех камер"""
        return self.cameras.values()

    def get_camera_stats(self):
        """Статистика всех камер"""
        return {cam_id: cam.get_stats() for cam_id, cam in self.cameras.items()}

    def stop_all(self):
        """Остановка всех камер"""
        for camera in self.cameras.values():
            camera.stop()
        self.cameras.clear()