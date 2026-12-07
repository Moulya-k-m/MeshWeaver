import time


class NodeFailureRecovery:

    def __init__(self, task_store):
        self.task_store = task_store
        self.recovery_history = []

    async def recover_node(self, node_id):
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("node_id must be a non-empty string")

        recovered = await self.task_store.requeue_from(node_id)

        self.recovery_history.append({
            "node_id": node_id,
            "recovered": recovered,
            "timestamp": time.time()
        })

        return recovered

    async def handle_peer_changes(self, changes):
        results = {}

        for change in changes:
            if not isinstance(change, (tuple, list)) or len(change) != 3:
                raise ValueError(
                    "Each peer change must contain node_id, old_state, new_state"
                )

            node_id, old_state, new_state = change

            if new_state != "DEAD":
                continue

            recovered = await self.recover_node(node_id)

            results[node_id] = results.get(node_id, 0) + recovered

        return results