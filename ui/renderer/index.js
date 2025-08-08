
async function runCommand() {
  const input = document.getElementById('commandInput').value;
  const output = document.getElementById('output');
  output.textContent = 'Running...';
  const result = await window.electronAPI.sendCommand(input);
  output.textContent = result || 'No response';
}
