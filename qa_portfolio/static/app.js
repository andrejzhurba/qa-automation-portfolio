const agentIdInput = document.getElementById("agent-id");
const callerInput = document.getElementById("caller");
const addAgentButton = document.getElementById("add-agent");
const incomingCallButton = document.getElementById("enqueue-call");
const agentsContainer = document.getElementById("agents");
const callsTable = document.querySelector("#calls tbody");
const message = document.getElementById("message");

async function request(path, body, headers = {}) {
  const options = {};
  if (body !== undefined) {
    options.method = "POST";
    options.headers = { "Content-Type": "application/json", ...headers };
    options.body = JSON.stringify(body);
  }

  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function renderAgent(agent) {
  const badge = document.createElement("span");
  badge.className = "agent";
  badge.textContent = `${agent.id}: ${agent.state}`;
  return badge;
}

function actionButton(call, action) {
  const button = document.createElement("button");
  button.type = "button";
  button.dataset.action = action;
  button.textContent = action === "answer" ? "Answer" : "End";
  button.addEventListener("click", () => {
    perform(() => request(`/api/calls/${call.id}/${action}`, {}), button);
  });
  return button;
}

function renderCall(call) {
  const row = document.createElement("tr");
  row.dataset.callId = call.id;
  row.dataset.status = call.status;

  for (const value of [call.seq, call.caller, call.status, call.agent_id ?? "—"]) {
    const cell = document.createElement("td");
    cell.textContent = value;
    row.append(cell);
  }

  const actions = document.createElement("td");
  if (call.status === "ringing") actions.append(actionButton(call, "answer"));
  if (call.status !== "ended") actions.append(actionButton(call, "end"));
  row.append(actions);
  return row;
}

async function refresh() {
  const state = await request("/api/state");
  agentsContainer.replaceChildren(...state.agents.map(renderAgent));
  callsTable.replaceChildren(...state.calls.map(renderCall));
}

async function perform(action, button) {
  button.disabled = true;
  try {
    await action();
    await refresh();
    message.textContent = "Operation completed";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

addAgentButton.addEventListener("click", () => {
  perform(() => request("/api/agents", { id: agentIdInput.value }), addAgentButton);
});

incomingCallButton.addEventListener("click", () => {
  const headers = { "Idempotency-Key": crypto.randomUUID() };
  perform(
    () => request("/api/calls", { caller: callerInput.value }, headers),
    incomingCallButton,
  );
});

refresh().catch((error) => { message.textContent = error.message; });
