const API='https://expense-tracker-project-bepi.onrender.com/api/expenses';


const form = document.getElementById('expense-form');
const descriptionInput = document.getElementById('description');
const amountInput = document.getElementById('amount');
const categoryInput = document.getElementById('category');
const messageEl = document.getElementById('message');
const listEl = document.getElementById('expense-list');

function showMessage(text, isError = false) {
  messageEl.textContent = text;
  messageEl.style.color = isError ? 'red' : 'green';
}

function renderExpenses(expenses) {
  listEl.innerHTML = '';

  if (expenses.length === 0) {
    listEl.innerHTML = '<li>No expenses yet. Add one above.</li>';
    return;
  }

  expenses.forEach((exp) => {
    const li = document.createElement('li');

    const span = document.createElement('span');
    span.textContent = `${exp.description} - ₦${Number(exp.amount).toFixed(2)} (${exp.category})`;

    const deleteBtn = document.createElement('button');
    deleteBtn.type = 'button';
    deleteBtn.textContent = 'Delete';
    deleteBtn.addEventListener('click', async () => {
      try {
        const res = await fetch(`${API}/${exp.id}`, { method: 'DELETE' });
        if (!res.ok) {
          const data = await res.json();
          showMessage(data.error || 'Cannot delete expense.', true);
          return;
        }
        showMessage('Deleted.');
        await loadExpenses();
      } catch {
        showMessage('Cannot reach server. Is Flask running?', true);
      }
    });

    li.appendChild(span);
    li.appendChild(deleteBtn);
    listEl.appendChild(li);
  });
}

async function loadExpenses() {
  try {
    const res = await fetch(API);
    if (!res.ok) throw new Error('Failed to load');
    const data = await res.json();
    renderExpenses(data);
  } catch {
    showMessage('Cannot reach server. Is Flask running on http://127.0.0.1:5000 ?', true);
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();

  const payload = {
    description: descriptionInput.value.trim(),
    amount: parseFloat(amountInput.value),
    category: categoryInput.value,
  };

  try {
    const res = await fetch(API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    if (!res.ok) {
      showMessage(data.error || 'Something went wrong.', true);
      return;
    }

    showMessage('Expense added!');
    form.reset();
    await loadExpenses();
  } catch {
    showMessage('Cannot reach server. Is Flask running?', true);
  }
});

// Load on page open
loadExpenses();