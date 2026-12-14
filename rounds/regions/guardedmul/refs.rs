        let StatementKindDebugInfo::Invoke(call) = &row.additional_kind_info else {
            continue;
        };
        let inputs: Vec<_> = call.ref_values.iter().map(|r| {
            let cells: Vec<_> = r.expression.cells.iter().map(ToString::to_string).collect();
            json!({"ty": ty(&r.ty), "id": r.ty.id, "cells": cells})
        }).collect();
        let branches: Vec<_> = inv.branches.iter().zip(&call.result_branch_changes).map(|(b,out)| {
            let target = match b.target {
                BranchTarget::Fallthrough => i+1,
                BranchTarget::Statement(s) => s.0,
            };
            let ap = if let ApChange::Known(n) = out.ap_change { Some(n) } else { None };
            let refs: Vec<_> = out.refs.iter().map(|r| {
                let cells: Vec<_> = r.expression.cells.iter().map(ToString::to_string).collect();
                json!({"ty": ty(&r.ty), "id": r.ty.id, "cells": cells})
            }).collect();
            json!({"target":target,"ap":ap,"tracks":out.ap_tracking_change==ApTrackingChange::None,
                "refs":refs, "results": b.results.iter().map(|v|v.id).collect::<Vec<_>>()})
        }).collect();
        assert_eq!(branches.len(),inv.branches.len());
        rows.push(json!({"stmt":i,"pc":row.start_offset,"end":row.end_offset,
            "lib":lib.generic_id.0.as_str(),"branches":branches,"inputs":inputs,
            "args":inv.args.iter().map(|v|v.id).collect::<Vec<_>>()}));
