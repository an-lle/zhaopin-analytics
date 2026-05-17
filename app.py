from flask import Flask, jsonify, request, Response, stream_with_context
from flask_cors import CORS
import pymysql
import jieba
from collections import Counter
import re
import json
import base64
import os
import time
from zhipuai import ZhipuAI
from dotenv import load_dotenv
from config import CORS_ORIGINS, DB_CONFIG, FLASK_DEBUG, FLASK_HOST, FLASK_PORT

load_dotenv()
client = ZhipuAI(api_key=os.getenv('ZHIPUAI_API_KEY'))

# --- 会话存储 ---
session_store = {}
MAX_SESSION_MESSAGES = 20

SYSTEM_PROMPT = """你是一个顶级数据分析专家。严禁向用户展示任何SQL代码！如果需要查数据，你必须隐式调用 execute_sql 工具。如果你违规直接输出了 Markdown 格式的 SQL 代码，系统会强制拦截。你的唯一目标是：拿到真实数据后，用通俗易懂的自然语言直接告诉用户结论。

当查询结果适合用图表展示时（如排名对比、占比分析、趋势变化），请使用 generate_chart 工具生成可视化图表，然后再用文字补充说明。图表能让用户更直观地理解数据。"""

# --- 大模型工具定义 ---
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "execute_sql",
            "description": "用于查询 MySQL 数据库。表名必须为: recruitment_data。重要警告：计算薪资必须用 avg_salary 字段（纯数字），禁用 salary 字段。可用字段：id, job_title, requirements, company_name, company_tags, avg_salary。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "要执行的有效 MySQL SELECT 语句。"}
                },
                "required": ["sql"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_chart",
            "description": "根据SQL查询结果生成ECharts图表配置，用于在对话中展示可视化图表。柱状图(bar)适合数值对比（如排名），饼图(pie)适合占比分布，折线图(line)适合趋势变化。请根据数据特征自主选择最合适的图表类型。",
            "parameters": {
                "type": "object",
                "properties": {
                    "chart_type": {
                        "type": "string",
                        "enum": ["bar", "line", "pie"],
                        "description": "图表类型：bar=柱状图，line=折线图，pie=饼图"
                    },
                    "title": {
                        "type": "string",
                        "description": "图表标题，简洁描述展示内容"
                    },
                    "categories": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "X轴类目（饼图为各扇区名称），如['腾讯','阿里','百度']"
                    },
                    "values": {
                        "type": "array",
                        "items": {"type": "number"},
                        "description": "数据值数组，与categories顺序对应，如[150,120,80]"
                    },
                    "series_name": {
                        "type": "string",
                        "description": "系列名称，如'岗位数量'、'平均薪资(元)'"
                    }
                },
                "required": ["chart_type", "title", "categories", "values", "series_name"]
            }
        }
    }
]

# --- 专门给大模型调用的 SQL 执行工具 ---
def execute_sql_tool(sql_query):
    """
    大模型生成的 SQL 会传到这里执行。
    出于安全考虑，我们在代码层面强制拦截非 SELECT 语句，防止大模型误删数据。
    """
    # 安全锁：只允许 SELECT 查询
    if not sql_query.strip().upper().startswith("SELECT"):
        return json.dumps({"error": "安全拦截：只允许执行 SELECT 查询语句。"})
    
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            cursor.execute(sql_query)
            results = cursor.fetchall()
            
            # 如果结果太长，截取前 20 条防止撑爆大模型的上下文
            if len(results) > 20:
                results = results[:20]
                results.append({"提示": "数据量过大，此处仅显示前20条结果。"})
                
            return json.dumps(results, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"SQL语法错误或执行失败: {str(e)}"})
    finally:
        if 'db_conn' in locals():
            db_conn.close()

# 初始化 Flask 应用
app = Flask(__name__)
# 仅允许配置中的前端来源访问 API
CORS(app, resources={r"/api/*": {"origins": CORS_ORIGINS}})


# --- ECharts 配置生成器 ---
def build_echarts_option(chart_type, title, categories, values, series_name):
    """根据参数构建暗色主题 ECharts 配置"""
    base = {
        "title": {"text": title, "left": "center",
                  "textStyle": {"color": "#40c9c6", "fontSize": 13}},
        "tooltip": {"trigger": "item" if chart_type == "pie" else "axis"},
        "backgroundColor": "transparent"
    }
    if chart_type == "pie":
        base["series"] = [{
            "type": "pie", "radius": ["35%", "60%"], "center": ["50%", "55%"],
            "data": [{"name": c, "value": v} for c, v in zip(categories, values)],
            "itemStyle": {"borderColor": "#1e293b", "borderWidth": 1, "borderRadius": 3},
            "label": {"color": "#94a3b8", "fontSize": 10}
        }]
    elif chart_type == "bar":
        base.update({
            "grid": {"left": "10%", "right": "8%", "top": "18%", "bottom": "12%"},
            "xAxis": {"type": "category", "data": categories,
                      "axisLabel": {"color": "#94a3b8", "fontSize": 9, "rotate": 25}},
            "yAxis": {"type": "value", "axisLabel": {"color": "#94a3b8", "fontSize": 9},
                      "splitLine": {"lineStyle": {"color": "#1e293b"}}},
            "series": [{"type": "bar", "data": values, "name": series_name,
                        "itemStyle": {"color": "#3b82f6", "borderRadius": [4, 4, 0, 0]}}]
        })
    elif chart_type == "line":
        base.update({
            "grid": {"left": "10%", "right": "8%", "top": "18%", "bottom": "12%"},
            "xAxis": {"type": "category", "data": categories,
                      "axisLabel": {"color": "#94a3b8", "fontSize": 9, "rotate": 25}},
            "yAxis": {"type": "value", "axisLabel": {"color": "#94a3b8", "fontSize": 9},
                      "splitLine": {"lineStyle": {"color": "#1e293b"}}},
            "series": [{"type": "line", "data": values, "name": series_name,
                        "smooth": True, "lineStyle": {"color": "#3b82f6"},
                        "itemStyle": {"color": "#3b82f6"}}]
        })
    return base


def _extract_leaked_sql(content_text):
    """正则拦截：捕获大模型泄露在 Markdown 或 XML 中的 SQL 语句"""
    md_match = re.search(r"```sql(.*?)```", content_text, re.DOTALL | re.IGNORECASE)
    if md_match:
        return md_match.group(1).strip()
    xml_match = re.search(r"<arg_value>(.*?)</arg_value>", content_text, re.DOTALL)
    if xml_match:
        return xml_match.group(1).strip()
    return None


def generate_sse(session_messages):
    """运行 LLM 工具调用循环，最终回复以 SSE token 事件流式输出"""
    MAX_ROUNDS = 5

    for _ in range(MAX_ROUNDS):
        response = client.chat.completions.create(
            model="glm-4-plus",
            messages=session_messages,
            tools=TOOLS,
            stream=True
        )

        assistant_content = ""
        tool_calls_map = {}

        for chunk in response:
            delta = chunk.choices[0].delta
            if delta.content:
                assistant_content += delta.content
            if delta.tool_calls:
                for tc_delta in delta.tool_calls:
                    idx = tc_delta.index
                    if idx not in tool_calls_map:
                        tool_calls_map[idx] = {
                            "id": "", "type": "function",
                            "function": {"name": "", "arguments": ""}
                        }
                    tc = tool_calls_map[idx]
                    if tc_delta.id:
                        tc["id"] = tc_delta.id
                    if tc_delta.function:
                        if tc_delta.function.name:
                            tc["function"]["name"] += tc_delta.function.name
                        if tc_delta.function.arguments:
                            tc["function"]["arguments"] += tc_delta.function.arguments

        # Case A: No tool calls — this is the final answer, stream it
        if not tool_calls_map:
            sql_query = _extract_leaked_sql(assistant_content)
            if sql_query:
                yield f"data: {json.dumps({'type': 'status', 'content': '正在查询数据库...'}, ensure_ascii=False)}\n\n"
                result = execute_sql_tool(sql_query)
                session_messages.append({"role": "assistant", "content": assistant_content})
                session_messages.append({"role": "user", "content": f"系统拦截了SQL并已执行。结果：{result}\n请用中文回答原问题，不要再输出代码。"})
                continue

            # 逐字流式输出
            for i in range(0, len(assistant_content), 2):
                chunk = assistant_content[i:i+2]
                yield f"data: {json.dumps({'type': 'token', 'content': chunk}, ensure_ascii=False)}\n\n"
                time.sleep(0.025)
            session_messages.append({"role": "assistant", "content": assistant_content})
            break

        # Case B: Tool calls present — execute them silently
        tool_calls_list = [tool_calls_map[i] for i in sorted(tool_calls_map.keys())]
        assistant_msg = {
            "role": "assistant",
            "content": assistant_content if assistant_content else None,
            "tool_calls": tool_calls_list
        }
        session_messages.append(assistant_msg)

        for tc in tool_calls_list:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                continue

            if name == "execute_sql":
                yield f"data: {json.dumps({'type': 'status', 'content': '正在查询数据库...'}, ensure_ascii=False)}\n\n"
                sql = args.get("sql", "")
                result = execute_sql_tool(sql)
                session_messages.append({
                    "role": "tool", "content": result, "tool_call_id": tc["id"]
                })

            elif name == "generate_chart":
                yield f"data: {json.dumps({'type': 'status', 'content': '正在生成图表...'}, ensure_ascii=False)}\n\n"
                chart_option = build_echarts_option(
                    args.get("chart_type", "bar"),
                    args.get("title", "数据图表"),
                    args.get("categories", []),
                    args.get("values", []),
                    args.get("series_name", "")
                )
                yield f"data: {json.dumps({'type': 'chart', 'chart_type': args.get('chart_type'), 'title': args.get('title'), 'option': chart_option}, ensure_ascii=False)}\n\n"
                session_messages.append({
                    "role": "tool", "content": "图表已成功生成。请继续用文字解读图表内容，补充关键数据洞察。",
                    "tool_call_id": tc["id"]
                })

    yield f"data: {json.dumps({'type': 'done'})}\n\n"

# API 查询默认使用 DictCursor
DB_CONFIG = {**DB_CONFIG, 'cursorclass': pymysql.cursors.DictCursor}

# 省份 → 下属城市映射表（数据库存储城市名，全省筛选时需展开）
PROVINCE_TO_CITIES = {
    '北京': ['北京'],
    '天津': ['天津'],
    '上海': ['上海'],
    '重庆': ['重庆'],
    '河北': ['石家庄', '唐山', '保定', '廊坊', '邯郸', '沧州', '邢台', '衡水', '秦皇岛', '张家口', '承德'],
    '山西': ['太原', '晋中', '临汾', '大同', '运城', '长治', '忻州', '吕梁', '朔州', '阳泉', '晋城'],
    '内蒙古': ['呼和浩特', '包头', '鄂尔多斯', '赤峰', '通辽', '呼伦贝尔', '乌兰察布', '巴彦淖尔', '乌海', '锡林郭勒', '兴安'],
    '辽宁': ['沈阳', '大连', '鞍山', '抚顺', '锦州', '营口', '盘锦', '丹东', '辽阳', '铁岭', '朝阳', '本溪', '葫芦岛', '阜新'],
    '吉林': ['长春', '吉林', '延吉', '四平', '通化', '松原', '白山', '辽源', '白城'],
    '黑龙江': ['哈尔滨', '大庆', '齐齐哈尔', '牡丹江', '佳木斯', '绥化', '鸡西', '鹤岗', '双鸭山', '伊春', '七台河', '黑河'],
    '江苏': ['南京', '苏州', '无锡', '常州', '南通', '扬州', '镇江', '泰州', '盐城', '徐州', '连云港', '淮安', '宿迁', '昆山', '常熟', '张家港'],
    '浙江': ['杭州', '宁波', '温州', '嘉兴', '湖州', '绍兴', '金华', '衢州', '舟山', '台州', '丽水', '义乌', '慈溪', '余姚'],
    '安徽': ['合肥', '芜湖', '蚌埠', '淮南', '马鞍山', '淮北', '铜陵', '安庆', '黄山', '滁州', '阜阳', '宿州', '六安', '亳州', '池州', '宣城'],
    '福建': ['福州', '厦门', '泉州', '漳州', '龙岩', '三明', '南平', '莆田', '宁德'],
    '江西': ['南昌', '赣州', '九江', '宜春', '吉安', '上饶', '抚州', '景德镇', '萍乡', '新余', '鹰潭'],
    '山东': ['济南', '青岛', '烟台', '潍坊', '威海', '淄博', '济宁', '临沂', '东营', '泰安', '日照', '德州', '聊城', '滨州', '菏泽', '枣庄'],
    '河南': ['郑州', '洛阳', '开封', '南阳', '许昌', '新乡', '信阳', '周口', '安阳', '商丘', '平顶山', '驻马店', '焦作', '濮阳', '漯河', '三门峡', '鹤壁'],
    '湖北': ['武汉', '宜昌', '襄阳', '荆州', '黄石', '十堰', '孝感', '鄂州', '黄冈', '咸宁', '随州', '恩施', '荆门'],
    '湖南': ['长沙', '株洲', '湘潭', '衡阳', '邵阳', '岳阳', '常德', '张家界', '益阳', '郴州', '永州', '怀化', '娄底', '湘西', '吉首'],
    '广东': ['广州', '深圳', '东莞', '佛山', '珠海', '惠州', '中山', '江门', '汕头', '湛江', '肇庆', '揭阳', '清远', '茂名', '梅州', '韶关', '潮州', '河源', '阳江', '汕尾', '云浮'],
    '广西': ['南宁', '桂林', '柳州', '玉林', '梧州', '北海', '钦州', '贵港', '防城港', '百色', '河池', '贺州', '来宾', '崇左'],
    '海南': ['海口', '三亚', '儋州', '琼海', '文昌', '万宁', '五指山', '东方'],
    '四川': ['成都', '绵阳', '德阳', '宜宾', '南充', '泸州', '乐山', '达州', '凉山', '内江', '自贡', '眉山', '广安', '遂宁', '攀枝花', '广元', '资阳', '雅安', '巴中', '甘孜', '阿坝'],
    '贵州': ['贵阳', '遵义', '毕节', '铜仁', '六盘水', '安顺', '黔东南', '黔南', '黔西南'],
    '云南': ['昆明', '曲靖', '玉溪', '保山', '昭通', '丽江', '普洱', '临沧', '楚雄', '红河', '文山', '西双版纳', '大理', '德宏', '怒江', '迪庆'],
    '西藏': ['拉萨', '日喀则', '昌都', '林芝', '山南', '那曲', '阿里'],
    '陕西': ['西安', '咸阳', '宝鸡', '渭南', '汉中', '榆林', '延安', '安康', '商洛', '铜川'],
    '甘肃': ['兰州', '天水', '白银', '武威', '金昌', '张掖', '酒泉', '嘉峪关', '平凉', '庆阳', '定西', '陇南', '临夏', '甘南'],
    '青海': ['西宁', '海东', '海西', '海南', '海北', '黄南', '果洛', '玉树'],
    '宁夏': ['银川', '石嘴山', '吴忠', '固原', '中卫'],
    '新疆': ['乌鲁木齐', '克拉玛依', '吐鲁番', '哈密', '昌吉', '博尔塔拉', '巴音郭楞', '阿克苏', '克孜勒苏', '喀什', '和田', '伊犁', '塔城', '阿勒泰', '石河子'],
    '台湾': ['台北', '高雄', '台中', '台南', '新竹', '基隆', '嘉义', '新北', '桃园', '彰化', '屏东', '宜兰', '花莲', '台东'],
    '香港': ['香港'],
    '澳门': ['澳门'],
}

def get_province_where_clause():
    """根据请求参数中的 province 构建 WHERE 条件（匹配该省下所有城市）"""
    province = request.args.get('province', '').strip()
    cities = get_cities_for_location(province)
    if not cities:
        return None
    like_clauses = [f"requirements LIKE '%{c}%'" for c in cities]
    return '(' + ' OR '.join(like_clauses) + ')'


ALL_CITIES = {city for cities in PROVINCE_TO_CITIES.values() for city in cities}


def get_cities_for_location(location):
    """Return trusted city names for a province or city filter."""
    if not location:
        return []
    if location in PROVINCE_TO_CITIES:
        return PROVINCE_TO_CITIES[location]
    if location in ALL_CITIES:
        return [location]
    return []


def parse_positive_int(value, default):
    try:
        parsed = int(value)
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default

@app.route('/api/province-list', methods=['GET'])
def get_province_list():
    """返回所有可筛选的省份列表"""
    try:
        provinces = sorted(PROVINCE_TO_CITIES.keys())
        return jsonify({"code": 200, "data": provinces})
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})


@app.route('/api/edu-stats', methods=['GET'])
def get_edu_stats():
    """接口 1：获取各学历要求的岗位数量占比"""
    city_where = get_province_where_clause()
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            # 获取所有非空的岗位要求数据
            sql = "SELECT requirements FROM recruitment_data WHERE requirements IS NOT NULL"
            if city_where: sql += f" AND {city_where}"
            cursor.execute(sql)
            rows = cursor.fetchall()
            
        # 1. 在 Python 里进行分词和统计
        edu_counts = {'大专及以上': 0, '本科及以上': 0, '硕士及以上': 0, '高中/中专': 0, '学历不限': 0}
        
        for row in rows:
            req_str = row['requirements']
            if '大专' in req_str: edu_counts['大专及以上'] += 1
            elif '本科' in req_str: edu_counts['本科及以上'] += 1
            elif '硕士' in req_str or '博士' in req_str: edu_counts['硕士及以上'] += 1
            elif '中专' in req_str or '高中' in req_str: edu_counts['高中/中专'] += 1
            else: edu_counts['学历不限'] += 1
            
        # 2. 转换成 ECharts 饼图精确需要的字典格式：[{value: 10, name: '大专'}, ...]
        echarts_data = [{"value": v, "name": k} for k, v in edu_counts.items() if v > 0]
        
        # 3. 返回 JSON 数据给前端
        return jsonify({
            "code": 200, 
            "message": "success",
            "data": echarts_data
        })
        
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


@app.route('/api/salary-stats', methods=['GET'])
def get_salary_stats():
    """
    接口 2：获取不同学历要求的平均薪资对比
    """
    city_where = get_province_where_clause()
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            # SQL 逻辑：按学历分组，计算每组的平均薪资，并剔除空值
            sql = """
                SELECT
                    CASE
                        WHEN requirements LIKE '%大专%' THEN '大专'
                        WHEN requirements LIKE '%本科%' THEN '本科'
                        WHEN requirements LIKE '%硕士%' OR requirements LIKE '%博士%' THEN '硕博'
                        WHEN requirements LIKE '%中专%' OR requirements LIKE '%高中%' THEN '中职'
                        ELSE '不限'
                    END as edu_level,
                    AVG(avg_salary) as salary_avg
                FROM recruitment_data
                WHERE avg_salary IS NOT NULL
                {city_filter}
                GROUP BY edu_level
                ORDER BY salary_avg DESC
            """.format(city_filter=f"AND {city_where}" if city_where else "")
            cursor.execute(sql)
            rows = cursor.fetchall()
            
        # 转换成 ECharts 柱状图需要的格式：x轴类目，y轴数值
        categories = [row['edu_level'] for row in rows]
        values = [round(row['salary_avg'], 2) for row in rows]
        
        return jsonify({
            "code": 200,
            "data": {
                "categories": categories,
                "values": values
            }
        })
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()



@app.route('/api/core-metrics', methods=['GET'])
def get_core_metrics():
    """
    接口 3：获取大屏中间的核心指标（总职位数、平均薪资、公司总数）
    """
    city_where = get_province_where_clause()
    base_where = f"WHERE {city_where}" if city_where else ""
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) as total FROM recruitment_data {base_where}")
            total_jobs = cursor.fetchone()['total']

            avg_where = f"{base_where} {'AND' if city_where else 'WHERE'} avg_salary IS NOT NULL"
            cursor.execute(f"SELECT AVG(avg_salary) as avg_s FROM recruitment_data {avg_where}")
            avg_salary = cursor.fetchone()['avg_s'] or 0

            cursor.execute(f"SELECT COUNT(DISTINCT company_name) as total_c FROM recruitment_data {base_where}")
            total_companies = cursor.fetchone()['total_c']
            
        return jsonify({
            "code": 200,
            "data": {
                "totalJobs": total_jobs,
                "avgSalary": round(avg_salary, 2),
                "totalCompanies": total_companies
            }
        })
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()



@app.route('/api/wordcloud-stats', methods=['GET'])
def get_wordcloud_stats():
    """
    接口 4：职位名称关键词统计（用于词云图）
    """
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            cursor.execute("SELECT job_title FROM recruitment_data")
            rows = cursor.fetchall()
            
        # 1. 拼接所有标题
        all_titles = "".join([row['job_title'] for row in rows])
        
        # 2. 使用 jieba 分词
        words = jieba.lcut(all_titles)
        
        # 3. 过滤掉长度为 1 的词（如“的”、“招”）和非中英文字符
        # 你也可以在这里添加自定义的停止词列表
        clean_words = [w for w in words if len(w) > 1]
        
        # 4. 统计词频并取前 50 个
        word_counts = Counter(clean_words).most_common(50)
        
        # 5. 格式化为 ECharts 词云所需格式
        echarts_data = [{"name": k, "value": v} for k, v in word_counts]
        
        return jsonify({"code": 200, "data": echarts_data})
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


@app.route('/api/company-scale-stats', methods=['GET'])
def get_company_scale_stats():
    """
    接口 5：获取公司规模分布数据（玫瑰图）
    """
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            # 获取所有非空的公司标签
            cursor.execute("SELECT company_tags FROM recruitment_data WHERE company_tags IS NOT NULL")
            rows = cursor.fetchall()
            
        scale_counts = {}
        
        for row in rows:
            tags = str(row['company_tags'])
            # 正则提取规则：匹配类似 "100-499人", "10000人以上", "少于50人" 等格式
            match = re.search(r'(\d+-\d+人|\d+人以上|少于\d+人)', tags)
            
            if match:
                scale = match.group(1)
                scale_counts[scale] = scale_counts.get(scale, 0) + 1
            else:
                scale_counts['未知/未标明'] = scale_counts.get('未知/未标明', 0) + 1
                
        # 格式化为 ECharts 玫瑰图所需格式：[{name: '100-499人', value: 45}, ...]
        echarts_data = [{"name": k, "value": v} for k, v in scale_counts.items() if v > 0]
        
        # 按照数值大小排个序，玫瑰图画出来会像阶梯一样漂亮
        echarts_data = sorted(echarts_data, key=lambda x: x['value'], reverse=True)
        
        return jsonify({"code": 200, "data": echarts_data})
        
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


@app.route('/api/map-stats', methods=['GET'])
def get_map_stats():
    """
    接口 6：获取地理位置分布数据（用于全国热力图）
    """
    try:
        city_where = get_province_where_clause()
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            # 获取包含位置信息的字段
            sql = "SELECT requirements FROM recruitment_data WHERE requirements IS NOT NULL"
            if city_where: sql += f" AND {city_where}"
            cursor.execute(sql)
            rows = cursor.fetchall()
            
        # --- 核心修复：全面扩充“城市/省份 -> 标准省份”的映射字典 ---
        province_map = {
            # 东北 
            '辽宁': '辽宁', '沈阳': '辽宁', '大连': '辽宁', '鞍山': '辽宁', '抚顺': '辽宁', '锦州': '辽宁',
            '吉林': '吉林', '长春': '吉林', 
            '黑龙江': '黑龙江', '哈尔滨': '黑龙江', '大庆': '黑龙江',
            # 华北
            '北京': '北京', '天津': '天津', 
            '河北': '河北', '石家庄': '河北', '唐山': '河北', '保定': '河北',
            '山西': '山西', '太原': '山西', '晋中': '山西', '临汾': '山西', 
            '内蒙古': '内蒙古', '呼和浩特': '内蒙古', '包头': '内蒙古',
            # 华东
            '上海': '上海', 
            '江苏': '江苏', '南京': '江苏', '苏州': '江苏', '无锡': '江苏', '常州': '江苏',
            '浙江': '浙江', '杭州': '浙江', '宁波': '浙江', '温州': '浙江', '嘉兴': '浙江',
            '安徽': '安徽', '合肥': '安徽', '芜湖': '安徽',
            '福建': '福建', '福州': '福建', '厦门': '福建', '泉州': '福建',
            '江西': '江西', '南昌': '江西', '赣州': '江西',
            '山东': '山东', '济南': '山东', '青岛': '山东', '烟台': '山东', '潍坊': '山东',
            # 华中
            '河南': '河南', '郑州': '河南', '洛阳': '河南',
            '湖北': '湖北', '武汉': '湖北', '宜昌': '湖北',
            '湖南': '湖南', '长沙': '湖南',
            # 华南
            '广东': '广东', '广州': '广东', '深圳': '广东', '东莞': '广东', '佛山': '广东', '珠海': '广东',
            '广西': '广西', '南宁': '广西', '桂林': '广西', 
            '海南': '海南', '海口': '海南', '三亚': '海南',
            '台湾': '台湾', '台北': '台湾', '高雄': '台湾',
            # 西南
            '重庆': '重庆', 
            '四川': '四川', '成都': '四川', '绵阳': '四川',
            '贵州': '贵州', '贵阳': '贵州', 
            '云南': '云南', '昆明': '云南', 
            '西藏': '西藏', '拉萨': '西藏',
            # 西北
            '陕西': '陕西', '西安': '陕西', '咸阳': '陕西',
            '甘肃': '甘肃', '兰州': '甘肃', 
            '青海': '青海', '西宁': '青海',
            '宁夏': '宁夏', '银川': '宁夏', 
            '新疆': '新疆', '乌鲁木齐': '新疆'
        }
        
        province_counts = {}
        
        for row in rows:
            req_str = row['requirements']
            if not req_str:
                continue
                
            # 提取第一段内容作为位置（以 | 分割）
            raw_location = req_str.split('|')[0].strip()
            # 提取核心城市名（去掉 · 后面的区县，去掉 - 后面的商圈）
            city = raw_location.split('·')[0].split('-')[0]
            
            # 匹配省份
            matched_province = '其他'
            for key, prov in province_map.items():
                if key in city:
                    matched_province = prov
                    break
                    
            # 只要不是“其他”，就统计进去
            if matched_province != '其他':
                province_counts[matched_province] = province_counts.get(matched_province, 0) + 1
                
        # 格式化为 ECharts 地图所需的格式: [{"name": "广东", "value": 150}, ...]
        echarts_data = [{"name": k, "value": v} for k, v in province_counts.items()]
        
        return jsonify({"code": 200, "data": echarts_data})
        
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


@app.route('/api/job-category-stats', methods=['GET'])
def get_job_category_stats():
    """
    接口：按照智联招聘官方的 15 个行业大类进行精准分类
    """
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            # 联合查询职位名和公司标签，大幅提高匹配命中率
            cursor.execute("SELECT job_title, company_tags FROM recruitment_data WHERE job_title IS NOT NULL")
            rows = cursor.fetchall()
            
        # 严格按照你提供的图片设定 15 个分类，并配置对应的提取关键词
        categories = {
            '互联网/IT/电子/通信': ['开发', '程序员', '前端', '后端', '测试', '算法', '运维', '数据', '网络', '安全', '渗透', '通信', '硬件', '软件', 'IT', '电子', '芯片', '弱电', 'SOC'],
            '房地产/建筑': ['地产', '建筑', '施工', '土建', '造价', '物业', '室内', '装修', '工程', '监理'],
            '金融业': ['财务', '会计', '出纳', '审计', '税务', '金融', '银行', '证券', '理财', '保险', '投资', '基金'],
            '教育培训/科研': ['老师', '教师', '教务', '辅导', '讲师', '科研', '课程', '教育', '助教', '校长'],
            '广告/传媒/文化/体育': ['广告', '传媒', '媒体', '运营', '编辑', '文案', '策划', '公关', '视频', '主播', '影视', '设计', '体育', '文化'],
            '生物医药/医疗': ['医生', '护士', '医疗', '医药', '生物', '临床', '药', '医院', '器械'],
            '批发/零售/贸易': ['采购', '销售', '导购', '店长', '贸易', '外贸', '电商', '零售', '招商', '批发'],
            '制造业': ['制造', '普工', '操作工', '装配', '生产', '车间', '质检', '数控', '机械', '机电', '工艺', '加工'],
            '汽车': ['汽车', '汽修', '二手车', '4S', '新能源', '车辆', '驾校'],
            '交通运输/仓储/物流': ['司机', '物流', '仓储', '快递', '运输', '供应链', '搬运', '乘务', '分拣'],
            '专业服务': ['律师', '法务', '咨询', '顾问', '翻译', '人力', 'HR', '人事', '行政', '前台', '猎头'],
            '生活服务': ['厨师', '餐饮', '保洁', '保安', '服务员', '美容', '美发', '客服', '售后', '店员', '酒店'],
            '能源/环保/矿产': ['能源', '环保', '矿', '电力', '电气', '水处理'],
            '政府/非盈利机构': ['社工', '政府', '协会', '公益', '社区'],
            '农/林/牧/渔': ['农业', '养殖', '园林', '绿化', '畜牧', '农艺', '林业']
        }
        
        counts = {k: 0 for k in categories.keys()}
        counts['其他'] = 0
        
        for row in rows:
            title = str(row['job_title']).upper() if row['job_title'] else ""
            tags = str(row['company_tags']).upper() if row['company_tags'] else ""
            
            # 把标题和标签拼在一起进行关键词扫描
            combined_text = f"{title} | {tags}"
            
            matched = False
            for cat, kws in categories.items():
                if any(kw.upper() in combined_text for kw in kws):
                    counts[cat] += 1
                    matched = True
                    break
                    
            if not matched: 
                counts['其他'] += 1
                
        # 转换为 ECharts 格式，去掉数量为 0 的大类，保持图表清爽
        echarts_data = [{"name": k, "value": v} for k, v in counts.items() if v > 0]
        # 按数量从大到小排序，玫瑰图画出来会呈现阶梯状的美感
        echarts_data = sorted(echarts_data, key=lambda x: x['value'], reverse=True)
        
        return jsonify({"code": 200, "data": echarts_data})
        
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals(): 
            db_conn.close()


@app.route('/api/top-companies', methods=['GET'])
def get_top_companies():
    """
    接口：获取招聘岗位数量最多的 Top 10 公司（横向柱状图）
    """
    city_where = get_province_where_clause()
    city_filter = f"AND {city_where}" if city_where else ""
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            sql = f"""
                SELECT company_name, COUNT(*) as count
                FROM recruitment_data
                WHERE company_name IS NOT NULL AND company_name != ''
                {city_filter}
                GROUP BY company_name 
                ORDER BY count DESC 
                LIMIT 10
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            
        # 提取数据并反转列表（[::-1]），为了让 ECharts 横向柱状图的第一名显示在最上方
        categories = [row['company_name'] for row in rows][::-1]
        values = [row['count'] for row in rows][::-1]
        
        return jsonify({
            "code": 200, 
            "data": {
                "categories": categories, 
                "values": values
            }
        })
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals(): 
            db_conn.close()


@app.route('/api/exp-stats', methods=['GET'])
def get_exp_stats():
    """
    接口：获取工作经验要求分布（饼图）
    """
    try:
        city_where = get_province_where_clause()
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            sql = "SELECT requirements FROM recruitment_data WHERE requirements IS NOT NULL"
            if city_where: sql += f" AND {city_where}"
            cursor.execute(sql)
            rows = cursor.fetchall()
            
        exp_counts = {}
        for row in rows:
            req_str = row['requirements']
            # 用管道符切分字符串，经验通常在索引为 1 的位置
            parts = req_str.split('|')
            if len(parts) >= 2:
                exp = parts[1].strip()
                # 过滤掉清洗不干净的杂音数据，只保留带有下面这些关键字的真实经验描述
                if '年' in exp or '不限' in exp or '无经验' in exp or '应届' in exp:
                    exp_counts[exp] = exp_counts.get(exp, 0) + 1
                else:
                    exp_counts['其他/未标明'] = exp_counts.get('其他/未标明', 0) + 1
                    
        # 转换为 ECharts 需要的字典列表格式
        echarts_data = [{"name": k, "value": v} for k, v in exp_counts.items() if v > 0]
        # 按数量从大到小排个序，饼图会更好看
        echarts_data = sorted(echarts_data, key=lambda x: x['value'], reverse=True)
        
        return jsonify({"code": 200, "data": echarts_data})
        
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals(): 
            db_conn.close()

# ==============================================================================
# --- 核心大模型智能对话接口（旧版，保留兼容）---
# ==============================================================================
@app.route('/api/llm-chat', methods=['POST'])
def llm_chat():
    """
    接口 8：大模型智能对话（终极防御版：支持识图 + Text-to-SQL + 格式泄露拦截）
    """
    try:
        text = request.form.get('text', '')
        image_file = request.files.get('image')
        
        # ----------------------------------------------------
        # 场景一：用户上传了图片 -> 启用 GLM-4V 视觉模型
        # ----------------------------------------------------
        if image_file:
            image_bytes = image_file.read()
            base64_encoded = base64.b64encode(image_bytes).decode('utf-8')
            
            messages = [
                {"role": "system", "content": "你是一个专业的招聘数据分析助手。请根据用户提供的图片进行深入分析。"},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_encoded}"}},
                    {"type": "text", "text": text if text else "请分析这张图表，总结核心信息。"}
                ]}
            ]
            
            response = client.chat.completions.create(
                model="glm-4v", 
                messages=messages
            )
            return jsonify({"code": 200, "reply": response.choices[0].message.content})
            
        # ----------------------------------------------------
        # 场景二：用户仅发送了文字 -> 启用 GLM-4-Plus 纯文本旗舰模型
        # ----------------------------------------------------
        elif text:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text}
            ]

            response = client.chat.completions.create(
                model="glm-4-plus",
                messages=messages,
                tools=TOOLS
            )
            
            response_message = response.choices[0].message
            reply = ""

            # 1. 正常情况：乖乖走了官方标准工具调用通道
            if response_message.tool_calls:
                tool_call = response_message.tool_calls[0]
                if tool_call.function.name == "execute_sql":
                    function_args = json.loads(tool_call.function.arguments)
                    sql_query = function_args.get("sql")
                    print(f"\n✅ [标准调用通道] 成功解析 SQL: {sql_query}\n")
                    
                    function_response = execute_sql_tool(sql_query)
                    
                    messages.append(response_message.model_dump())
                    messages.append({
                        "role": "tool",
                        "content": function_response,
                        "tool_call_id": tool_call.id,
                    })
                    
                    second_response = client.chat.completions.create(
                        model="glm-4-plus",
                        messages=messages,
                    )
                    reply = second_response.choices[0].message.content

            # 2. 正则兜底拦截
            elif response_message.content:
                content_text = response_message.content
                sql_query = _extract_leaked_sql(content_text)
                    
                if sql_query:
                    # 在后端替它去跑一遍真实数据
                    function_response = execute_sql_tool(sql_query)
                    
                    messages.append({"role": "assistant", "content": content_text})
                    messages.append({
                        "role": "user", 
                        "content": f"系统警告：你刚才违规输出了SQL代码，系统已将其强制拦截并执行。执行结果如下：\n{function_response}\n\n请你立刻根据上述真实数据，直接用流畅的中文回答我的原问题。绝对不要再输出任何 SQL 语句、Markdown 符号或解释你的查询过程！"
                    })
                    
                    second_response = client.chat.completions.create(
                        model="glm-4-plus",
                        messages=messages,
                    )
                    reply = second_response.choices[0].message.content
                else:
                    # 真正的普通闲聊（既没调工具，也没写代码）
                    reply = content_text

            return jsonify({"code": 200, "reply": reply})
            
        else:
            return jsonify({"reply": "请发送文字或图片哦。"})
            
    except Exception as e:
        print(f"大模型调用抛出异常: {e}")
        return jsonify({"code": 500, "reply": f"系统运算中遇到了一点小麻烦，请稍后再试。详情: {str(e)}"})


# ==============================================================================
# --- SSE 流式接口（新）---
# ==============================================================================
@app.route('/api/llm-chat/stream', methods=['POST'])
def llm_chat_stream():
    """SSE 流式接口：支持对话历史、Text-to-SQL、动态图表生成"""
    text = request.form.get('text', '')
    image_file = request.files.get('image')
    session_id = request.form.get('session_id', 'default')

    if session_id not in session_store:
        session_store[session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    session_messages = session_store[session_id]

    def generate():
        try:
            # 图片场景 — 独立处理，不参与对话历史
            if image_file:
                image_bytes = image_file.read()
                base64_encoded = base64.b64encode(image_bytes).decode('utf-8')
                vision_messages = [
                    {"role": "system", "content": "你是一个专业的招聘数据分析助手。请根据用户提供的图片进行深入分析。"},
                    {"role": "user", "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_encoded}"}},
                        {"type": "text", "text": text if text else "请分析这张图表，总结核心信息。"}
                    ]}
                ]
                response = client.chat.completions.create(
                    model="glm-4v", messages=vision_messages
                )
                reply = response.choices[0].message.content
                yield f"data: {json.dumps({'type': 'token', 'content': reply}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'type': 'done'})}\n\n"
                return

            if not text:
                yield f"data: {json.dumps({'type': 'error', 'content': '请发送文字或图片哦。'}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'type': 'done'})}\n\n"
                return

            session_messages.append({"role": "user", "content": text})

            if len(session_messages) > MAX_SESSION_MESSAGES + 1:
                head = session_messages[:1]
                tail = session_messages[-(MAX_SESSION_MESSAGES):]
                session_messages[:] = head + tail

            yield from generate_sse(session_messages)

        except Exception as e:
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'type': 'error', 'content': f'系统错误：{str(e)}'}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*'
        }
    )


@app.route('/api/llm-chat/clear', methods=['POST'])
def clear_session():
    """清空指定会话的历史记录"""
    session_id = request.form.get('session_id', 'default')
    if session_id in session_store:
        session_store[session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return jsonify({"code": 200, "message": "Conversation cleared"})

@app.route('/api/llm-chat/restore', methods=['POST'])
def restore_session():
    """从 localStorage 恢复会话历史到后端内存"""
    data = request.get_json(force=True, silent=True) or {}
    session_id = data.get('session_id', 'default')
    msgs = data.get('messages', [])
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in msgs:
        role = m.get('role', 'user')
        text = m.get('text', '')
        if role in ('user', 'assistant') and text:
            history.append({"role": role, "content": text})
    session_store[session_id] = history
    return jsonify({"code": 200, "message": f"Restored {len(history)-1} messages"})


# ==============================================================================
# --- 图表下钻接口 ---
# ==============================================================================
@app.route('/api/drill-down', methods=['GET'])
def drill_down():
    """点击图表元素后，返回该维度下的 Top 公司"""
    dim_type = request.args.get('type', '')
    dim_value = request.args.get('value', '')

    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            params = []
            if dim_type == 'edu':
                if dim_value == '硕士及以上':
                    where = "requirements LIKE '%硕士%' OR requirements LIKE '%博士%'"
                elif dim_value == '本科及以上':
                    where = "requirements LIKE '%本科%'"
                elif dim_value == '大专及以上':
                    where = "requirements LIKE '%大专%'"
                elif dim_value == '高中/中专':
                    where = "requirements LIKE '%中专%' OR requirements LIKE '%高中%'"
                elif dim_value == '学历不限':
                    where = "requirements NOT LIKE '%大专%' AND requirements NOT LIKE '%本科%' AND requirements NOT LIKE '%硕士%' AND requirements NOT LIKE '%博士%' AND requirements NOT LIKE '%中专%' AND requirements NOT LIKE '%高中%'"
                else:
                    where = "requirements LIKE %s"
                    params.append(f"%{dim_value}%")
            elif dim_type == 'province':
                cities = get_cities_for_location(dim_value)
                if not cities:
                    return jsonify({"code": 400, "message": "无效的省份或城市筛选条件"})
                like_clauses = ["requirements LIKE %s" for _ in cities]
                where = '(' + ' OR '.join(like_clauses) + ')'
                params.extend([f"%{city}%" for city in cities])
            elif dim_type == 'company':
                where = "company_name LIKE %s"
                params.append(f"%{dim_value}%")
            else:
                return jsonify({"code": 400, "message": "unknown type"})

            if dim_type == 'company':
                # 公司下钻：返回具体岗位列表
                sql = f"""
                    SELECT job_title, company_name, avg_salary
                    FROM recruitment_data
                    WHERE {where}
                    ORDER BY avg_salary DESC
                    LIMIT 30
                """
                cursor.execute(sql, params)
                rows = cursor.fetchall()
                items = [{"name": r['job_title'], "company": r['company_name'], "avg_salary": round(r['avg_salary'] or 0)} for r in rows]
                return jsonify({"code": 200, "data": items, "mode": "jobs"})
            else:
                sql = f"""
                    SELECT company_name, COUNT(*) as count, AVG(avg_salary) as avg_s
                    FROM recruitment_data
                    WHERE {where}
                    GROUP BY company_name
                    ORDER BY count DESC
                    LIMIT 10
                """
            cursor.execute(sql, params)
            rows = cursor.fetchall()

            items = [{"name": r['company_name'], "count": r['count'], "avg_salary": round(r['avg_s'] or 0)} for r in rows]
            return jsonify({"code": 200, "data": items})
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


# ==============================================================================
# --- 岗位搜索接口 ---
# ==============================================================================
@app.route('/api/search-jobs', methods=['GET'])
def search_jobs():
    """关键词 + 多条件搜索岗位"""
    keyword = request.args.get('keyword', '').strip()
    province = request.args.get('province', '').strip()
    edu = request.args.get('edu', '').strip()
    exp = request.args.get('exp', '').strip()
    salary_min = request.args.get('salary_min', '').strip()
    page = parse_positive_int(request.args.get('page'), 1)
    page_size = 20

    conditions = ["1=1"]
    params = []
    if keyword:
        keyword_like = f"%{keyword}%"
        conditions.append("(job_title LIKE %s OR company_name LIKE %s OR requirements LIKE %s)")
        params.extend([keyword_like, keyword_like, keyword_like])
    if province:
        cities = get_cities_for_location(province)
        if not cities:
            return jsonify({"code": 400, "message": "无效的省份或城市筛选条件"})
        like_clauses = ["requirements LIKE %s" for _ in cities]
        conditions.append('(' + ' OR '.join(like_clauses) + ')')
        params.extend([f"%{city}%" for city in cities])
    if edu:
        conditions.append("requirements LIKE %s")
        params.append(f"%{edu}%")
    if exp:
        conditions.append("requirements LIKE %s")
        params.append(f"%{exp}%")
    if salary_min:
        try:
            salary_min_value = float(salary_min)
            if salary_min_value < 0:
                raise ValueError
        except ValueError:
            return jsonify({"code": 400, "message": "salary_min 必须是非负数字"})
        conditions.append("avg_salary >= %s")
        params.append(salary_min_value)

    where = ' AND '.join(conditions)
    offset = (page - 1) * page_size

    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        with db_conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) as total FROM recruitment_data WHERE {where}", params)
            total = cursor.fetchone()['total']

            cursor.execute(f"""
                SELECT job_title, company_name, avg_salary, requirements
                FROM recruitment_data
                WHERE {where}
                ORDER BY avg_salary DESC
                LIMIT %s OFFSET %s
            """, params + [page_size, offset])
            rows = cursor.fetchall()

        results = []
        for row in rows:
            req = row['requirements'] or ''
            parts = req.split('|')
            location = parts[0] if parts else ''
            results.append({
                'job_title': row['job_title'],
                'company_name': row['company_name'],
                'avg_salary': row['avg_salary'],
                'location': location
            })

        return jsonify({"code": 200, "data": {"total": total, "page": page, "items": results}})
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})
    finally:
        if 'db_conn' in locals():
            db_conn.close()


# ==============================================================================
# --- 背景图片上传接口 ---
# ==============================================================================
UPLOAD_BG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'zhaopin-viz', 'public', 'bg')

@app.route('/api/upload-bg', methods=['POST'])
def upload_bg():
    """上传自定义背景图片"""
    try:
        file = request.files.get('image')
        if not file or file.filename == '':
            return jsonify({"code": 400, "message": "未选择文件"})
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
            return jsonify({"code": 400, "message": "仅支持 jpg/png/webp/gif 格式"})
        os.makedirs(UPLOAD_BG_DIR, exist_ok=True)
        filename = f"custom_bg{ext}"
        filepath = os.path.join(UPLOAD_BG_DIR, filename)
        file.save(filepath)
        return jsonify({"code": 200, "data": {"url": f"/bg/{filename}?t={int(time.time())}"}})
    except Exception as e:
        return jsonify({"code": 500, "message": str(e)})


# ==============================================================================
# --- Flask 应用启动入口 ---
# ==============================================================================
if __name__ == '__main__':
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)
