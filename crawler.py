import argparse
import gitlab
import json
import os
from datetime import datetime

def crawl_with_gitlab_lib_fixed(project_id=None):
    # 配置信息
    private_token = '***Your token here***'
    base_url = 'https://git.tsinghua.edu.cn'
    output_dir = 'mr_data'

    # 如果没有通过参数传入 project_id，尝试从环境变量读取
    if not project_id:
        project_id = os.environ.get('GITLAB_PROJECT_ID')

    # 如果仍然没有，交互式提示用户输入，若为空则退出
    if not project_id:
        try:
            project_id = input('请输入 GitLab 项目 ID (例如 owner/name)，或按回车取消: ').strip()
        except Exception:
            project_id = None

    if not project_id:
        print('未提供 project_id，脚本退出。可使用 --project-id 参数或设置环境变量 GITLAB_PROJECT_ID。')
        return
    
    print("=== GitLab MR 爬虫 ===")
    print(f"项目: {project_id}")
    
    try:
        # 连接GitLab - 使用更安全的连接方式
        print("正在连接GitLab...")
        gl = gitlab.Gitlab(base_url, private_token=private_token)
        
        # 使用更安全的方式获取当前用户
        print("正在验证认证...")
        try:
            # 尝试获取当前用户信息
            current_user = gl.user
            if current_user is None:
                # 如果直接获取失败，尝试通过API获取
                user_data = gl.http_get("/user")
                print(f"✓ 认证成功! 用户: {user_data.get('name', 'Unknown')}")
            else:
                print(f"✓ 认证成功! 用户: {current_user.name}")
        except Exception as e:
            print(f"⚠️ 获取用户信息失败，但继续执行: {e}")
        
        # 获取项目
        print(f"正在获取项目: {project_id}")
        try:
            project = gl.projects.get(project_id)
            print(f"✓ 项目信息: {project.name}")
            if project.description:
                print(f"项目描述: {project.description}")
            print(f"项目URL: {project.web_url}")
        except gitlab.exceptions.GitlabGetError as e:
            print(f"✗ 获取项目失败: {str(e)}")
            return
        
        # 获取merge requests
        print("正在获取merge requests列表...")
        try:
            mrs = project.mergerequests.list(
                state='merged',
                order_by='updated_at',
                sort='desc',
                get_all=True
            )
            
            print(f"✓ 找到 {len(mrs)} 个已合并的MR")
            
            if len(mrs) == 0:
                print("\n没有找到已合并的MR")
                print("正在检查所有状态的MR...")
                
                all_mrs = project.mergerequests.list(state='all', get_all=True)
                state_count = {}
                for mr in all_mrs:
                    state = mr.state
                    state_count[state] = state_count.get(state, 0) + 1
                
                print(f"所有MR状态统计: {state_count}")
                
                if len(all_mrs) == 0:
                    print("项目中没有任何merge request")
                    print("请先创建一些merge request后再运行此脚本")
                    return
                else:
                    print("项目中存在MR，但没有已合并的状态")
                    return
        except Exception as e:
            print(f"✗ 获取MR列表失败: {str(e)}")
            return
        
        # 处理每个MR
        print(f"\n开始处理 {len(mrs)} 个MR...")
        success_count = 0
        
        for i, mr in enumerate(mrs, 1):
            print(f"[{i}/{len(mrs)}] 处理 MR !{mr.iid}: {mr.title}")
            
            try:
                # 获取详细信息
                full_mr = project.mergerequests.get(mr.iid)
                
                # 获取变更
                changes = full_mr.changes()
                
                # 构建数据
                mr_data = {
                    'id': full_mr.id,
                    'iid': full_mr.iid,
                    'title': full_mr.title,
                    'description': full_mr.description or "",
                    'state': full_mr.state,
                    'created_at': full_mr.created_at,
                    'merged_at': full_mr.merged_at,
                    'web_url': full_mr.web_url,
                    'changes_count': len(changes.get('changes', [])),
                    'changes': changes.get('changes', []),
                    'diff_refs': changes.get('diff_refs', {})
                }
                
                # 添加作者信息（安全地获取）
                if hasattr(full_mr, 'author') and full_mr.author:
                    mr_data['author'] = {
                        'name': full_mr.author.get('name', 'Unknown'),
                        'username': full_mr.author.get('username', 'unknown')
                    }
                else:
                    mr_data['author'] = {'name': 'Unknown', 'username': 'unknown'}

                # 可选：抓取 comments (notes) 与 discussions
                def _safe_get(obj, key):
                    try:
                        return getattr(obj, key)
                    except Exception:
                        try:
                            return obj.get(key)
                        except Exception:
                            return None

                comments = []
                discussions = []
                try:
                    notes = full_mr.notes.list(get_all=True)
                    for note in notes:
                        author = _safe_get(note, 'author') or {}
                        comments.append({
                            'id': _safe_get(note, 'id'),
                            'body': _safe_get(note, 'body'),
                            'author': {
                                'name': author.get('name', 'Unknown') if isinstance(author, dict) else _safe_get(author, 'name') or 'Unknown',
                                'username': author.get('username', 'unknown') if isinstance(author, dict) else _safe_get(author, 'username') or 'unknown'
                            },
                            'created_at': _safe_get(note, 'created_at'),
                            'system': _safe_get(note, 'system') or False
                        })
                except Exception as e:
                    print(f"    ⚠️ 获取 comments 失败: {e}")

                try:
                    discs = full_mr.discussions.list(get_all=True)
                    for d in discs:
                        # discussion 可能包含 notes 列表（dicts）或 Note 对象
                        disc_notes = []
                        raw_notes = _safe_get(d, 'attributes') and _safe_get(d, 'attributes').get('notes') if _safe_get(d, 'attributes') else _safe_get(d, 'notes')
                        if raw_notes is None:
                            # 退回到尝试调用 d.notes.list()
                            try:
                                raw_notes = d.notes.list(get_all=True)
                            except Exception:
                                raw_notes = []

                        for n in raw_notes or []:
                            if isinstance(n, dict):
                                nauthor = n.get('author', {})
                                disc_notes.append({
                                    'id': n.get('id'),
                                    'body': n.get('body'),
                                    'author': {
                                        'name': nauthor.get('name', 'Unknown'),
                                        'username': nauthor.get('username', 'unknown')
                                    },
                                    'created_at': n.get('created_at'),
                                    'resolvable': n.get('resolvable', False),
                                    'resolved': n.get('resolved', False)
                                })
                            else:
                                nauthor = _safe_get(n, 'author') or {}
                                disc_notes.append({
                                    'id': _safe_get(n, 'id'),
                                    'body': _safe_get(n, 'body'),
                                    'author': {
                                        'name': nauthor.get('name', 'Unknown') if isinstance(nauthor, dict) else _safe_get(nauthor, 'name') or 'Unknown',
                                        'username': nauthor.get('username', 'unknown') if isinstance(nauthor, dict) else _safe_get(nauthor, 'username') or 'unknown'
                                    },
                                    'created_at': _safe_get(n, 'created_at'),
                                    'resolvable': _safe_get(n, 'resolvable') or False,
                                    'resolved': _safe_get(n, 'resolved') or False
                                })

                        discussions.append({'id': _safe_get(d, 'id') or _safe_get(d, 'discussion_id'), 'notes': disc_notes})
                except Exception as e:
                    print(f"    ⚠️ 获取 discussions 失败: {e}")

                # 将 comments/discussions 写入数据（默认包含）
                mr_data['comments'] = comments
                mr_data['discussions'] = discussions
                
                # 保存数据
                if not os.path.exists(output_dir):
                    os.makedirs(output_dir)
                
                filename = f"mr_{full_mr.iid}.json"
                filepath = os.path.join(output_dir, filename)
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(mr_data, f, ensure_ascii=False, indent=2)
                
                print(f"  ✓ 已保存: {filename} (变更文件: {mr_data['changes_count']})")
                success_count += 1
                
            except Exception as e:
                print(f"  ✗ 处理失败: {str(e)}")
                continue
        
        print(f"\n🎉 完成! 成功处理 {success_count}/{len(mrs)} 个MR")
        if success_count > 0:
            print(f"📁 数据保存在: {os.path.abspath(output_dir)}")
            
    except Exception as e:
        print(f"✗ 发生错误: {str(e)}")
        print("错误类型:", type(e).__name__)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='GitLab MR 爬虫 — 支持通过参数或环境变量传入 project_id')
    parser.add_argument('--project-id', '-p', default=os.environ.get('GITLAB_PROJECT_ID'),
                        help='GitLab 项目 ID，例如 owner/name。也可通过环境变量 GITLAB_PROJECT_ID 设置')
    args = parser.parse_args()

    crawl_with_gitlab_lib_fixed(args.project_id)