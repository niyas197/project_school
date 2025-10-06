document.getElementById('ping').addEventListener('click', async () => {
const res = await fetch('/health');
const json = await res.json();
document.getElementById('out').textContent = JSON.stringify(json, null, 2);
});