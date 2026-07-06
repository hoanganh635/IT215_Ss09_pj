from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Any, List
from datetime import datetime, timezone

app = FastAPI()

tasks_db = [
    {
        "id": 1,
        "title": "Thiet ke database Shop AI",
        "description": "Xay dung bang va toi uu index",
        "assignee": "QuyDev",
        "priority": 1,
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2,
        "title": "Code bo API Authen",
        "description": "Trien khai filter verify JWT token",
        "assignee": "FixerQ",
        "priority": 2,
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]


class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)
    assignee: str = Field(..., min_length=1, pattern=r'^\S+(\s\S+)*$')
    priority: int = Field(..., ge=1, le=5)


class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., min_length=1)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_envelope(status_code: int, message: str, data: Any, error: Optional[str], path: str):
    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": now_iso(),
        "path": path
    }


class AppException(Exception):
    def __init__(self, status_code: int, message: str, error: str, path: str):
        self.status_code = status_code
        self.message = message
        self.error = error
        self.path = path


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content=build_envelope(exc.status_code, exc.message, None, exc.error, exc.path)
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=build_envelope(
            500,
            "Lỗi: Hệ thống đã xảy ra sự cố ngoài dự kiến!",
            None,
            "ERR-SYS-500: Internal server error occurred.",
            str(request.url.path)
        )
    )


@app.exception_handler(status.HTTP_422_UNPROCESSABLE_ENTITY)
async def validation_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=422,
        content=build_envelope(
            422,
            "Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
            None,
            "ERR-VAL-422: Validation error at Request Body fields constraint layout.",
            str(request.url.path)
        )
    )


from fastapi.exceptions import RequestValidationError


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=build_envelope(
            422,
            "Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
            None,
            "ERR-VAL-422: Validation error at Request Body fields constraint layout.",
            str(request.url.path)
        )
    )


@app.get("/tasks")
async def get_all_tasks(request: Request, status: Optional[str] = None):
    result = tasks_db
    if status is not None:
        result = [t for t in tasks_db if t["status"] == status]
    return build_envelope(200, "Lấy danh sách công việc thành công!", result, None, str(request.url.path))


@app.post("/tasks", status_code=201)
async def create_task(task_in: TaskCreateSchema, request: Request):
    for t in tasks_db:
        if t["title"] == task_in.title:
            raise AppException(
                400,
                "Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
                "ERR-TASK-01: Task conflict: Title field duplicates an existing record.",
                str(request.url.path)
            )

    new_id = max([t["id"] for t in tasks_db], default=0) + 1
    new_task = {
        "id": new_id,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.assignee,
        "priority": task_in.priority,
        "status": "todo",
        "created_at": now_iso()
    }
    tasks_db.append(new_task)
    return build_envelope(201, "Khởi tạo công việc mới thành công!", new_task, None, str(request.url.path))


@app.put("/tasks/{task_id}")
async def update_task_status(task_id: int, status_in: TaskStatusUpdateSchema, request: Request):
    target = None
    for t in tasks_db:
        if t["id"] == task_id:
            target = t
            break

    if target is None:
        raise AppException(
            404,
            "Lỗi: Không tìm thấy công việc trong hệ thống!",
            "ERR-TASK-03: Task not found with the given id.",
            str(request.url.path)
        )

    if target["status"] == "done":
        raise AppException(
            400,
            "Lỗi: Công việc đã hoàn thành, không thể cập nhật lùi trạng thái!",
            "ERR-TASK-04: Task already done, backward status update is not allowed.",
            str(request.url.path)
        )

    target["status"] = status_in.status
    return build_envelope(200, "Cập nhật tiến độ công việc thành công!", target, None, str(request.url.path))


def calculate_team_metrics():
    total_tasks = len(tasks_db)
    completed_tasks = len([t for t in tasks_db if t["status"] == "done"])
    completion_rate_percentage = round((completed_tasks / total_tasks * 100), 2) if total_tasks > 0 else 0.0
    return total_tasks, completed_tasks, completion_rate_percentage


@app.get("/tasks/analytics/dashboard")
async def get_dashboard_analytics(request: Request):
    total_tasks, completed_tasks, completion_rate_percentage = calculate_team_metrics()
    data = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate_percentage
    }
    return build_envelope(200, "Lấy số liệu thống kê hiệu suất nhóm thành công!", data, None, str(request.url.path))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)