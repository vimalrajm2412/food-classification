let detectedFoods = [];

function safeId(name) {
  return name.replace(/\s+/g, "_").toLowerCase(); // lemon rice → lemon_rice
}

document.getElementById("imageInput").addEventListener("change", (event) => {
  const file = event.target.files[0];
  const preview = document.getElementById("preview");
  if (file) {
    const reader = new FileReader();
    reader.onload = () => {
      preview.src = reader.result;
      preview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  }
});

async function detectFood() {
  const imageInput = document.getElementById("imageInput").files[0];
  if (!imageInput) return alert("Please upload an image!");

  showLoading(true);

  try {
    const formData = new FormData();
    formData.append("image", imageInput);
    const res = await fetch("/detect", { method: "POST", body: formData });

    if (!res.ok) throw new Error("Detection API not available");
    const data = await res.json();

    detectedFoods = data.foods || [];
    if (detectedFoods.length === 0) throw new Error("No foods detected!");
  } catch (err) {
    console.warn("⚠️ Using mock data:", err.message);
    detectedFoods = ["Lemon Rice", "Curd", "Papad"];
  }

  showLoading(false);
  updateFoodList();
  document.getElementById("foodSection").classList.remove("hidden");
  document.getElementById("weightModeSection").classList.remove("hidden");
}

function updateFoodList() {
  const list = document.getElementById("foodList");
  list.innerHTML = "";
  detectedFoods.forEach(food => {
    const li = document.createElement("li");
    li.textContent = food;
    list.appendChild(li);
  });
}

function addExtraFood() {
  const newFood = document.getElementById("extraFood").value.trim();
    if (newFood) {
      detectedFoods.push(newFood);
      updateFoodList();
      document.getElementById("extraFood").value = "";
  }
}

async function estimateWeight(mode) {
  const container = document.getElementById("weightInputs");
  container.innerHTML = "";
  document.getElementById("weightSection").classList.remove("hidden");

  if (mode === "auto") {
    const imageInput = document.getElementById("imageInput").files[0];
    if (!imageInput) return alert("Please upload an image!");

    showLoading(true);
    try {
      const formData = new FormData();
      formData.append("image", imageInput);
      const res = await fetch("/estimate", { method: "POST", body: formData });

      if (!res.ok) throw new Error("Estimate API not available");
      const data = await res.json();

      if (data.weights) {
        Object.entries(data.weights).forEach(([food, weight]) => {
          const id = safeId(food);
          const div = document.createElement("div");
          div.innerHTML = `<label>${food}:</label> 
            <input type="number" id="w_${id}" value="${weight.toFixed(1)}">`;
          container.appendChild(div);
        });
      } else throw new Error("No weights returned!");
    } catch (err) {
      console.warn("⚠️ Using mock weights:", err.message);
      detectedFoods.forEach(food => {
        const id = safeId(food);
        const div = document.createElement("div");
        div.innerHTML = `<label>${food}:</label> 
          <input type="number" id="w_${id}" value="${Math.floor(Math.random()*150)+50}">`;
        container.appendChild(div);
      });
    }
    showLoading(false);
  } else {
    detectedFoods.forEach(food => {
      const id = safeId(food);
      const div = document.createElement("div");
      div.innerHTML = `<label>${food}:</label> 
        <input type="number" id="w_${id}" placeholder="Enter weight (g)">`;
      container.appendChild(div);
    });
  }
}

async function calculateNutrition() {
  const weights = {};
  detectedFoods.forEach(food => {
    const id = safeId(food);
    const val = parseFloat(document.getElementById(`w_${id}`).value || 0);
    weights[food.toLowerCase().replace(/ \s+/g, "")] = val;

  });

  showLoading(true);
  try {
    const res = await fetch("/nutrition", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ weights }),
    });

    if (!res.ok) throw new Error("Nutrition API not available");
    const data = await res.json();

    displayNutrition(data);
  } catch (err) {
    console.warn("⚠️ Using mock nutrition:", err.message);

    const details = Object.entries(weights).map(([food, w]) => ({
      food,
      calories: (w * 1.2).toFixed(1),
      protein: (w * 0.02).toFixed(1),
      carbs: (w * 0.15).toFixed(1),
      fat: (w * 0.01).toFixed(1)
    }));
    const totalCalories = details.reduce((sum, d) => sum + parseFloat(d.calories), 0).toFixed(1);
    displayNutrition({ total_calories: totalCalories, details });
  }
  showLoading(false);
}

function displayNutrition(data) {
  const out = document.getElementById("nutritionOutput");
  out.innerHTML = `<p><strong>Total Calories:</strong> ${data.total_calories} kcal</p>`;
  data.details.forEach(d => {
    out.innerHTML += `<p>${d.food}: ${d.calories} kcal | P: ${d.protein}g | C: ${d.carbs}g | F: ${d.fat}g</p>`;
  });
  document.getElementById("nutritionSection").classList.remove("hidden");
}

function showLoading(show) {
  document.getElementById("loading").classList.toggle("hidden", !show);
}
