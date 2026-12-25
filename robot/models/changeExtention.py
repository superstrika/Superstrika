from ultralytics import YOLO

# Load your custom or pretrained .pt model
model = YOLO("/Users/noam/Documents/src/Superstrika/robot/models/best.pt")  # replace with your model path

# Export the model to ONNX format
model.export(format="onnx", dynamic=True)