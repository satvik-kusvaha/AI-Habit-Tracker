/* ===========================
        Quest Modal (PIXEL STYLE)
=========================== */
let selectedQuest = null;
function openQuestModalFromElement(el) {
    selectedQuest = el;
    document.getElementById("modalTitle").innerText = el.dataset.title;
    document.getElementById("modalDescription").innerText = el.dataset.description;
    document.getElementById("modalDueDate").innerText = el.dataset.due;
    document.getElementById("modalDifficulty").innerText = el.dataset.difficulty;

    document.getElementById("questModal").classList.add("show");
}

function outsideQuestModalClose(event) {
    const modalContent = document.querySelector(".modal-content");

    if (!modalContent.contains(event.target)) {
        closeQuestModal();
    }
}

function closeQuestModal() {
    document.getElementById("questModal").classList.remove("show");
    window.location.reload();
}

function closeQuestModal() {
    document.getElementById("questModal").classList.remove("show");
}

async function completeQuest() {
    const response = await fetch("/complete_quest", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            id: selectedQuest.dataset.id
        })
    });

    const data = await response.json();

    if (data.success) {
        closeQuestModal();
        window.location.reload();
    }
}
/* ===========================
        Pie Charts
=========================== */

async function loadCharts() {

    const category_ctx = document.getElementById("categoryChart");
    const difficulty_ctx = document.getElementById("difficultyChart");


    // Category Pie Chart
    const category_response = await fetch("/category_data");
    const category_data = await category_response.json();
    console.log(category_data);

   new Chart(category_ctx, {

    type: "pie",

    data: {
        labels: category_data.labels,

        datasets: [{
            data: category_data.values,

            backgroundColor: [
                "#3fffd8",
                "#ff4d6d",
                "#ffd166",
                "#8338ec",
                "#06d6a0"
            ],

            borderColor: "#111",

            borderWidth: 3
        }]
    },

    options:{
        responsive:false
    }

    });


    // Difficulty Pie Chart
    const difficulty_response = await fetch("/difficulty_data");
    const difficulty_data = await difficulty_response.json();
    console.log(difficulty_data);

    new Chart(difficulty_ctx, {

    type:"pie",

    data:{
        labels:difficulty_data.labels,

        datasets:[{

            data:difficulty_data.values,

            backgroundColor:[
                "#ff4d6d",
                "#3fffd8",
                "#ffd166"
            ],

            borderColor:"#111",

            borderWidth:3
        }]
    },

    options:{
        responsive:false
    }

    });
}

/* ===========================
        Productivity Graph
=========================== */
fetch("/productivity_data")
.then(response => response.json())
.then(data => {


const ctx = document
    .getElementById("productivityChart");


new Chart(ctx, {

    type:"line",

    data:{
        labels:data.dates,

        datasets:[{

            label:"XP Earned",

            data:data.xp,

            tension:0.4,

            borderWidth:3,

            pointRadius:5

        }]
    },


    options:{


        scales:{


            y:{
                beginAtZero:true,
                ticks: {
                    stepSize: 10
                }
            }

        },


        plugins:{

            legend:{
                display:true
            }

        }

    }

});


});

// Run charts
loadCharts();

/* ===========================
        AI Productivity Suggestions
=========================== */

async function loadProductivityFeedback() {

    const suggestionsElement = document.getElementById("suggestions");

    // Make sure the element exists on this page
    if (!suggestionsElement) {
        return;
    }

    try {

        const response = await fetch("/productivity_feedback");
        const data = await response.json();

        // No feedback has been generated yet
        if (data.status === "not_ready") {

            suggestionsElement.textContent =
                "No suggestions available yet.";

            return;
        }

        // Clear the loading text
        suggestionsElement.innerHTML = "";

        // Display recommendations
        if (data.recommendations && data.recommendations.length > 0) {

            data.recommendations.forEach(recommendation => {

                const p = document.createElement("p");

                p.textContent = "• " + recommendation;

                suggestionsElement.appendChild(p);

            });

        } else {

            suggestionsElement.textContent =
                "No specific recommendations available.";

        }

    } catch (error) {

        console.error(
            "Error loading productivity feedback:",
            error
        );

        suggestionsElement.textContent =
            "Unable to load suggestions.";

    }
}


// Run AI feedback
loadProductivityFeedback();