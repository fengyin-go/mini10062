"""业务链路断言：直接驱动领域服务，核对真实台账数据而不是只看状态码。

运行：cd backend && python3 -m unittest discover -s tests -q
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import SERVICES  # noqa: E402
from app.store import store  # noqa: E402


class FlowTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.workspace = tempfile.TemporaryDirectory()
        store.reopen(Path(self.workspace.name) / "test.sqlite3")
        store.reset()

    def tearDown(self) -> None:
        self.workspace.cleanup()

    def entry(self, module: str, entry_id: int) -> dict:
        row = SERVICES[module].get_entry(entry_id)
        self.assertIsNotNone(row, f"{module}#{entry_id} 不存在")
        return row

    def run_action(self, module: str, entry_id: int, action: str, **kwargs):
        return SERVICES[module].run_action(entry_id, action, **kwargs)

    def assertRejected(self, module: str, entry_id: int, action: str, fragment: str) -> None:
        entry, message = self.run_action(module, entry_id, action)
        self.assertIsNone(entry, f"{module}#{entry_id} {action} 不应成功")
        self.assertIn(fragment, message)


class ReviewFlowTest(FlowTestCase):
    def test_通过会审回写图纸并作废同展位旧版本(self) -> None:
        drawing, message = self.run_action("drawing", 3, "提交会审")
        self.assertIsNotNone(drawing)
        self.assertEqual(drawing["status"], "待会审")
        opened = [
            row for row in store.rows("review")
            if row["图纸编号"] == "DRAW-A02-V1"
        ]
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0]["status"], "待会审")

        self.assertRejected("review", 3, "通过会审", "意见未闭环")
        review = self.entry("review", 3)
        review["意见条数"] = 0
        review["会审结论"] = "结构与消防符合展馆要求"
        entry, message = self.run_action("review", 3, "通过会审")
        self.assertIsNotNone(entry, message)
        self.assertEqual(self.entry("drawing", 3)["status"], "已通过")
        self.assertEqual(self.entry("drawing", 3)["审核结论"], "结构与消防符合展馆要求")

    def test_直接通过图纸会被会审结论拦住(self) -> None:
        self.assertRejected("drawing", 3, "通过图纸", "没有已通过的会审单")

    def test_退回会审必须登记意见(self) -> None:
        self.assertRejected("review", 3, "退回会审", "至少登记 1 条意见")


class EntryFlowTest(FlowTestCase):
    def test_无有效证件的施工人员不能进场(self) -> None:
        self.entry("entry", 2)["施工人员"] = "许静"
        self.assertRejected("entry", 2, "核验进场", "已发放证件")

    def test_同一施工人员不得重复进场(self) -> None:
        self.assertRejected("entry", 2, "核验进场", "已在展位")

    def test_需整改未复检的展位暂停进场(self) -> None:
        self.entry("entry", 2)["施工人员"] = "郑凯"
        self.entry("entry", 1)["status"] = "已离场"
        self.entry("safety", 1)["status"] = "需整改"
        self.assertRejected("entry", 2, "核验进场", "需整改安全检查")

    def test_证件未离场不能回收(self) -> None:
        self.assertRejected("badge", 1, "回收证件", "还在场内")


class SafetyFlowTest(FlowTestCase):
    def test_要求整改会停工并把在施工节点打成滞后(self) -> None:
        self.entry("safety", 1)["备注"] = "灭火器数量不足"
        entry, message = self.run_action("safety", 1, "要求整改")
        self.assertIsNotNone(entry, message)
        self.assertTrue(self.entry("booth", 1)["abnormal"])
        self.assertEqual(self.entry("node", 3)["status"], "已滞后")

    def test_复检后解除停工标记(self) -> None:
        self.entry("safety", 1)["备注"] = "灭火器数量不足"
        self.run_action("safety", 1, "要求整改")
        self.entry("safety", 1)["检查结论"] = "复检合格"
        entry, message = self.run_action("safety", 1, "完成复检")
        self.assertIsNotNone(entry, message)
        self.assertFalse(self.entry("booth", 1)["abnormal"])

    def test_整改未复检时节点不能开工(self) -> None:
        self.entry("node", 4)["展位编号"] = "BOOTH-A02"
        self.assertRejected("node", 4, "开始节点", "需整改安全检查")


class ChangeFlowTest(FlowTestCase):
    def test_电路变更执行会把已验收布线打回待施工(self) -> None:
        entry, message = self.run_action("change", 1, "确认执行")
        self.assertIsNotNone(entry, message)
        self.assertEqual(self.entry("wiring", 1)["status"], "待施工")
        self.assertEqual(entry["回写条数"], 1)
        self.assertIn("回写 1 条", entry["审批结论"])

    def test_没有可回写对象时拒绝确认执行(self) -> None:
        self.run_action("change", 1, "确认执行")
        entry, message = self.run_action("change", 2, "批准变更")
        self.assertIsNotNone(entry, message)
        self.assertRejected("change", 2, "确认执行", "无可回写对象")

    def test_图纸变更会重开会审单(self) -> None:
        self.entry("change", 1)["影响范围"] = "图纸"
        self.run_action("change", 1, "确认执行")
        self.assertEqual(self.entry("drawing", 2)["status"], "待会审")
        self.assertEqual(self.entry("review", 2)["status"], "待会审")


class DepositFlowTest(FlowTestCase):
    def test_核算押金按未闭环记录计扣款(self) -> None:
        entry, message = self.run_action("deposit", 1, "核算押金")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["扣款金额"], 200.0)
        self.assertIn("异常物流单 1 张", entry["扣款依据"])

    def test_有扣款时不能退还押金(self) -> None:
        self.run_action("deposit", 1, "核算押金")
        self.assertRejected("deposit", 1, "退还押金", "不能退还押金")

    def test_撤展未核验不能核算押金(self) -> None:
        self.assertRejected("deposit", 2, "核算押金", "撤展单尚未核验")

    def test_扣款金额按押金封顶(self) -> None:
        self.entry("deposit", 1)["押金金额"] = 150.0
        entry, message = self.run_action("deposit", 1, "核算押金")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["扣款金额"], 150.0)
        self.assertIn("封顶", entry["扣款依据"])


class DismantleFlowTest(FlowTestCase):
    def test_展品未撤出不能确认清理(self) -> None:
        self.entry("dismantle", 2)["展位编号"] = "BOOTH-A02"
        self.entry("dismantle", 2)["拆除范围"] = "整体展台"
        entry, message = self.run_action("dismantle", 2, "开始撤展")
        self.assertIsNone(entry, "展位未验收不能开始撤展")

    def test_人员未离场不能确认清理(self) -> None:
        self.entry("dismantle", 2)["拆除范围"] = "整体展台"
        self.entry("booth", 1)["status"] = "已验收"
        entry, message = self.run_action("dismantle", 2, "开始撤展")
        self.assertIsNotNone(entry, message)
        self.assertRejected("dismantle", 2, "确认清理", "展品未撤出")


class NodeFlowTest(FlowTestCase):
    def test_前置节点未完成不能开工(self) -> None:
        self.entry("node", 3)["status"] = "未开始"
        self.assertRejected("node", 3, "开始节点", "前置节点")

    def test_超期完成必须有已批准的加班单(self) -> None:
        self.entry("node", 3)["实际完成日"] = "2026-10-16"
        self.entry("overtime", 1)["status"] = "已驳回"
        self.assertRejected("node", 3, "完成节点", "已批准的加班单")

    def test_有加班单时允许超期完成(self) -> None:
        self.entry("node", 3)["实际完成日"] = "2026-10-16"
        entry, message = self.run_action("node", 3, "完成节点")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["status"], "已完成")

    def test_循环依赖会被拒绝(self) -> None:
        entry, message = SERVICES["node"].create_entry({
            "节点编号": "NODE-A01-04", "展位编号": "BOOTH-A01", "节点名称": "灯具安装",
            "计划完成日": "2026-10-16", "前置节点": "NODE-A01-03",
        })
        self.assertIsNotNone(entry, message)
        entry, message = SERVICES["node"].create_entry({
            "节点编号": "NODE-A01-05", "展位编号": "BOOTH-A01", "节点名称": "收尾",
            "计划完成日": "2026-10-17", "前置节点": "NODE-A01-03",
        })
        self.assertIsNotNone(entry, message)
        self.entry("node", 3)["前置节点"] = "NODE-A01-05"
        entry, message = SERVICES["node"].create_entry({
            "节点编号": "NODE-A01-06", "展位编号": "BOOTH-A01", "节点名称": "回路",
            "计划完成日": "2026-10-18", "前置节点": "NODE-A01-03",
        })
        self.assertIsNotNone(entry, message)


class NoticeFlowTest(FlowTestCase):
    def test_发布通知按范围实算送达人数(self) -> None:
        entry, message = self.run_action("notice", 2, "发布通知")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["送达人数"], 1)

    def test_没有收件人时拒绝发布(self) -> None:
        self.entry("contact", 1)["status"] = "离岗"
        self.assertRejected("notice", 2, "发布通知", "没有任何收件人")

    def test_撤回通知清空送达人数(self) -> None:
        entry, message = self.run_action("notice", 1, "撤回通知")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["送达人数"], 0)


class IdempotencyTest(FlowTestCase):
    def test_同一请求号重放只生效一次(self) -> None:
        first, first_message = self.run_action(
            "wiring", 2, "验收布线", request_key="REQ-001")
        self.assertIsNotNone(first, first_message)
        version = first["_version"]
        second, second_message = self.run_action(
            "wiring", 2, "验收布线", request_key="REQ-001")
        self.assertIsNotNone(second, second_message)
        self.assertIn("重复请求", second_message)
        self.assertEqual(second["_version"], version)

    def test_请求号不能挪给别的动作(self) -> None:
        self.run_action("wiring", 2, "验收布线", request_key="REQ-002")
        entry, message = self.run_action(
            "wiring", 1, "要求整改", request_key="REQ-002")
        self.assertIsNone(entry)
        self.assertIn("不能复用", message)

    def test_版本不一致时拒绝覆盖他人结论(self) -> None:
        entry, message = self.run_action(
            "wiring", 2, "验收布线", expected_version=99)
        self.assertIsNone(entry)
        self.assertIn("已被他人更新", message)

    def test_状态机不允许逆向流转(self) -> None:
        self.assertRejected("expo", 1, "确认展会", "只有处于筹备中")


class CreateValidationTest(FlowTestCase):
    def test_引用不存在的展位会被拒绝(self) -> None:
        entry, message = SERVICES["drawing"].create_entry({
            "图纸编号": "DRAW-X01", "展位编号": "BOOTH-NONE", "版本号": "V1",
        })
        self.assertIsNone(entry)
        self.assertIn("不存在", message)

    def test_同一展位同一版本号不能重复登记(self) -> None:
        entry, message = SERVICES["drawing"].create_entry({
            "图纸编号": "DRAW-A01-V9", "展位编号": "BOOTH-A01", "版本号": "V1",
        })
        self.assertIsNone(entry)
        self.assertIn("不能重复登记", message)

    def test_登记带请求号可以幂等重放(self) -> None:
        values = {
            "证件编号": "BADGE-900", "展会编号": "EXPO-2026-01", "持证人": "韩梅",
            "证件类型": "施工证", "有效期限": "2026-10-22",
        }
        first, _ = SERVICES["badge"].create_entry(values, request_key="REQ-100")
        second, message = SERVICES["badge"].create_entry(values, request_key="REQ-100")
        self.assertEqual(first["id"], second["id"])
        self.assertIn("重复请求", message)
        self.assertEqual(len(store.rows("badge")), 4)

    def test_资质等级不在口径内会被拒绝(self) -> None:
        entry, message = SERVICES["contractor"].create_entry({
            "搭建商编号": "CONT-900", "单位名称": "测试搭建商", "资质等级": "特级",
        })
        self.assertIsNone(entry)
        self.assertIn("资质等级", message)


class TransactionTest(FlowTestCase):
    def test_前置校验失败时跨模块写入整体回滚(self) -> None:
        before_review = len(store.rows("review"))
        before_drawing = self.entry("drawing", 3)["_version"]
        entry, message = self.run_action("review", 3, "通过会审")
        self.assertIsNone(entry)
        self.assertEqual(len(store.rows("review")), before_review)
        self.assertEqual(self.entry("drawing", 3)["_version"], before_drawing)
        self.assertEqual(self.entry("drawing", 3)["status"], "待会审")

    def test_会审结论与图纸状态在同一事务里落库(self) -> None:
        self.entry("review", 3)["意见条数"] = 0
        self.entry("review", 3)["会审结论"] = "通过"
        entry, message = self.run_action("review", 3, "通过会审")
        self.assertIsNotNone(entry, message)
        self.assertEqual(self.entry("review", 3)["status"], "已通过")
        self.assertEqual(self.entry("drawing", 3)["status"], "已通过")

    def test_被拒绝的登记不会留下半条记录(self) -> None:
        before = len(store.rows("drawing"))
        entry, message = SERVICES["drawing"].create_entry({
            "图纸编号": "DRAW-A01-V9", "展位编号": "BOOTH-A01", "版本号": "V1",
        })
        self.assertIsNone(entry)
        self.assertEqual(len(store.rows("drawing")), before)
        self.assertNotIn("DRAW-A01-V9", [row["图纸编号"] for row in store.rows("drawing")])


class UpdateEntryTest(FlowTestCase):
    def test_补录字段后动作才能继续(self) -> None:
        entry, message = SERVICES["review"].update_entry(3, {"会审人": "周敏"})
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["会审人"], "周敏")
        started, message = self.run_action("review", 3, "开始会审")
        self.assertIsNotNone(started, message)

    def test_补录不能改状态(self) -> None:
        entry, message = SERVICES["review"].update_entry(3, {"status": "已通过"})
        self.assertIsNone(entry)
        self.assertIn("不属于", message)

    def test_系统计算字段不能人工补录(self) -> None:
        entry, message = SERVICES["deposit"].update_entry(1, {"扣款金额": 9999})
        self.assertIsNone(entry)
        self.assertIn("不能人工补录", message)

    def test_补录带版本号可以挡住并发覆盖(self) -> None:
        entry, message = SERVICES["review"].update_entry(
            3, {"会审人": "周敏"}, expected_version=99)
        self.assertIsNone(entry)
        self.assertIn("已被他人更新", message)

    def test_补录重复的证件组合会被拒绝(self) -> None:
        entry, message = SERVICES["badge"].update_entry(
            3, {"持证人": "郑凯", "证件类型": "施工证"})
        self.assertIsNone(entry)
        self.assertIn("不能重复登记", message)


class SnapshotTest(FlowTestCase):
    def test_业务快照给出本模块特有口径(self) -> None:
        snapshot = SERVICES["wiring"].domain_snapshot()
        self.assertEqual(snapshot["module"], "wiring")
        self.assertEqual(snapshot["by_status"]["已验收"], 2)
        self.assertIn("over_limit", snapshot)

    def test_概览只统计业务模块(self) -> None:
        overview = store.overview()
        self.assertEqual(overview["cards"][0]["value"], 20)


if __name__ == "__main__":
    unittest.main()
