-- The verified-time review workflow can correct duration, attendance and verifier.
-- Contribution identity, source, owner and supply points remain immutable to the runtime.
grant update (minutes, attendance, recorded_by)
on relaygraph.contributions to relaygraph_app;
