import os
import urllib.request
import cv2
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

GITHUB_MODEL_URL = "https://github.com/Djennat/signbridge-models/releases/download/v1.0-models/best_model.pth"
LETTERS_AZ = [chr(ord("A") + i) for i in range(26)]

preprocess = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])


class SignLanguageResNet18(nn.Module):
    def __init__(self, num_classes=26):
        super().__init__()
        self.model = models.resnet18(weights=None)
        in_features = self.model.fc.in_features
        self.model.fc = nn.Sequential(
            nn.Dropout(0.5),
            nn.Linear(in_features, 512),
            nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(512, num_classes),
        )

    def forward(self, x):
        return self.model(x)


def load_asl_resnet18(local_weights_path="best_model.pth", device="cpu"):
    """Charge le modèle ResNet18 A–Z depuis un fichier local ou le télécharge depuis GitHub Releases."""
    if not os.path.exists(local_weights_path):
        print("Téléchargement de best_model.pth depuis GitHub...")
        urllib.request.urlretrieve(GITHUB_MODEL_URL, local_weights_path)
        print("OK - Téléchargement terminé.")

    model = SignLanguageResNet18(num_classes=26).to(device)
    ckpt = torch.load(local_weights_path, map_location=device, weights_only=False)
    state_dict = ckpt.get("model_state_dict", ckpt) if isinstance(ckpt, dict) else ckpt

    model.load_state_dict(state_dict, strict=True)
    model.eval()
    return model


def predict_letter_from_crop(model, crop_bgr, device="cpu", top_k=3):
    """Prédit la lettre (A–Z) à partir d'une image BGR découpée autour de la main."""
    crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(crop_rgb)
    tensor = preprocess(pil_img).unsqueeze(0).to(device)

    with torch.no_grad():
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1)[0]
        top_probs, top_indices = torch.topk(probs, k=top_k)

    return [
        (LETTERS_AZ[idx.item()], float(prob.item()))
        for prob, idx in zip(top_probs, top_indices)
    ]


if __name__ == "__main__":
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = load_asl_resnet18(local_weights_path="best_model.pth", device=device)

    dummy = torch.zeros(1, 3, 224, 224, device=device)
    with torch.no_grad():
        out = model(dummy)
    print(f"OK - ResNet18 A-Z chargé ({device}) | Sortie : {tuple(out.shape)}")
