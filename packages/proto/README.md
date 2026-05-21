# Agent Protobuf API

Generate Python stubs:

```bash
python -m grpc_tools.protoc -I. --python_out=../shared-python/src/portal_shared/proto --grpc_python_out=../shared-python/src/portal_shared/proto agent.proto
```

JSON equivalent: `packages/schemas/collection-manifest.schema.json`
