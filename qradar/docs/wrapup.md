# Wrap-up

## Next steps

- **Real data:** Adzuna keys in `.env`, `python -m cli.check_sources --live`, then `QRADAR_DATA_MODE=live`. Connect
  TenderNed only after checking its API and terms.
- **Measure the manual time** of the same research done by a colleague, to back any time-saved claim.
- **Review the hand labels** and extend the evaluation set with real vacancy texts.
- **Replace the placeholder assumptions** in `backend/data/assumptions.json` with real finance data.
- **Periodic monitoring:** a weekly job comparing trends across runs.
- **Internal skill gap:** available expertise next to market demand (only with permission and data minimisation).

## Clean up Azure resources

The resources from [setup.md](./setup.md) cost money while they exist. Cleaning up deletes the resource group
`foundry-hackathon-rg-<suffix>`: the Foundry resource and project (including all `qradar-*` agents), the model
deployment, Log Analytics and Application Insights.

```bash
bash qradar/infra/cleanup.sh        # reads qradar/.env, asks for confirmation
# or
az group delete --name foundry-hackathon-rg-<suffix> --yes --no-wait
```

Or in the [Azure Portal](https://portal.azure.com): **Resource groups** -> the group -> **Delete resource group**.
