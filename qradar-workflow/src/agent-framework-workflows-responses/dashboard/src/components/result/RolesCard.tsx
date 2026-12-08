import type { RoleRow } from "../../domain/types";
import { Presentation } from "../../domain/Presentation";
import { Bar, Card } from "../ui";

export function RolesCard({ roles }: { roles: RoleRow[] }) {
  return (
    <Card title="Demand per role" hint="Vacancies, weighted and de-duplicated. Margins are indicative (assumption).">
      <table>
        <thead>
          <tr>
            <th>Role</th>
            <th className="num">Index</th>
            <th style={{ width: "26%" }} />
            <th className="num">Growth</th>
            <th className="num">Margin</th>
            <th>Uncertainty</th>
          </tr>
        </thead>
        <tbody>
          {roles.map((role) => {
            const trend = role.growth === null ? "na" : role.growth > 0 ? "up" : "down";
            const arrow = role.growth === null ? "–" : role.growth > 0 ? "▲" : "▼";
            return (
              <tr key={role.label} className={role.growth === null ? "dim" : ""}>
                <td>
                  <b>{role.label}</b>
                </td>
                <td className="num">{role.index_text}</td>
                <td>
                  <Bar parts={[{ percent: Math.max(2, Math.min(100, role.index)) }]} />
                </td>
                <td className={`num ${trend}`}>
                  {arrow} {role.growth_text}
                </td>
                <td className="num">{role.margin_text}</td>
                <td>
                  <span className="dot" style={{ background: Presentation.uncertaintyColor(role.uncertainty) }} />
                  {role.uncertainty}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Card>
  );
}
