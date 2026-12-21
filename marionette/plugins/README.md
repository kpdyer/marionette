# Writing a Marionette plugin

A format calls a plugin with `module.function(arguments)`.
[`PIOA.eval_action()`](../executables/pioa.py) imports
`marionette.plugins._module` and calls the named Python function.
The leading underscore belongs only in the Python filename.

## Add an action

For an action that records the current phase locally, create
`marionette/plugins/_labels.py` in a source checkout.

```python
def set_phase(channel, marionette_state, input_args):
    marionette_state.set_local("phase", input_args[0])
    return True
```

Use the following block in a [format](../formats/README.md) and reference
`mark_ready` from a transition.

```text
action mark_ready:
  client labels.set_phase("ready")
```

The runtime passes three arguments.

- [`channel`](../channel.py) gives the action access to the connection.
- `marionette_state` holds local values for this model instance and global
  values shared across its replicas. Here, `get_local("phase")` will return
  `"ready"` on the client.
- `input_args` is the list of arguments from the format, here `["ready"]`.

The [loader](../dsl.py) generates matching actions for built-in `io`, `fte`
and `tg` calls. For custom plugins, write the other side's action explicitly
if it needs to do any work.

## Signal the outcome

- Return `True` when the action succeeds. The runtime advances to the next
  state and skips the rest of the block.
- Return `False` when the action could succeed later. The runtime can try
  another action in the block or retry on a later reactor tick.
- Raise an exception when the transition cannot succeed. The runtime tries
  the state's `error` transition, if present, when every candidate transition raises.

Avoid blocking the Twisted reactor while waiting for input. Several models
can share a channel. Check that the data belongs to your model before consuming
it. See [`io.gets()`](_io.py) for an example of restoring unmatched data
and preserving bytes that belong to the next message.
