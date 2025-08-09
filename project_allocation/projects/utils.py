import frappe
from frappe import _
import json
from frappe.utils import flt, cint

# ================================
# PROJECT ALLOCATION FUNCTIONS
# ================================

def get_project_allocation_data(main_project, company=None):
    """Get project allocation data for a main project"""
    try:
        filters = {"main_project": main_project}
        if company:
            filters["company"] = company
        
        allocation_doc = frappe.get_doc("Project Cost Allocation", filters)
        
        if not allocation_doc:
            return None
        
        # Get allocation details
        allocations = []
        for allocation in allocation_doc.allocations:
            allocations.append({
                "project": allocation.project,
                "percentage": allocation.percentage
            })
        
        return {
            "main_project": main_project,
            "company": allocation_doc.company,
            "allocations": allocations
        }
    except frappe.DoesNotExistError:
        return None
    except Exception as e:
        frappe.log_error(f"Error getting project allocation data: {str(e)}", "Project Allocation Error")
        return None

def allocate_project_cost(main_project, amount, company=None):
    """
    Allocate cost from main project to sub-projects based on allocation rules
    Returns a list of allocation entries
    """
    allocation_data = get_project_allocation_data(main_project, company)
    
    if not allocation_data:
        return [{"project": main_project, "amount": amount}]
    
    allocated_entries = []
    
    for allocation in allocation_data["allocations"]:
        allocated_amount = flt((flt(amount) * flt(allocation["percentage"])) / 100, 2)
        allocated_entries.append({
            "project": allocation["project"],
            "amount": allocated_amount,
            "percentage": allocation["percentage"]
        })
    
    return allocated_entries

def validate_project_has_allocation(project, company=None):
    """Check if a project has allocation rules defined"""
    try:
        filters = {"main_project": project}
        if company:
            filters["company"] = company
        
        return frappe.db.exists("Project Cost Allocation", filters)
    except Exception:
        return False

@frappe.whitelist()
def get_project_allocation_preview(main_project, amount, company=None):
    """
    Get preview of project allocation for given amount
    Used in client-side to show allocation preview
    """
    try:
        amount = flt(amount) if amount else 0
        allocations = allocate_project_cost(main_project, amount, company)
        
        return {
            "success": True,
            "allocations": allocations,
            "has_allocation": len(allocations) > 1
        }
    except Exception as e:
        frappe.log_error(f"Error in get_project_allocation_preview: {str(e)}", "Project Allocation Preview Error")
        return {
            "success": False,
            "message": str(e)
        }

# ================================
# DEPARTMENT ALLOCATION FUNCTIONS
# ================================

def get_department_allocation_data(main_department, company=None):
    """Get department allocation data for a main department"""
    try:
        filters = {"main_department": main_department}
        if company:
            filters["company"] = company
        
        allocation_doc = frappe.get_doc("Department Cost Allocation", filters)
        
        if not allocation_doc:
            return None
        
        # Get allocation details
        allocations = []
        for allocation in allocation_doc.allocations:
            allocations.append({
                "department": allocation.department,
                "percentage": allocation.percentage
            })
        
        return {
            "main_department": main_department,
            "company": allocation_doc.company,
            "allocations": allocations
        }
    except frappe.DoesNotExistError:
        return None
    except Exception as e:
        frappe.log_error(f"Error getting department allocation data: {str(e)}", "Department Allocation Error")
        return None

def allocate_department_cost(main_department, amount, company=None):
    """
    Allocate cost from main department to sub-departments based on allocation rules
    Returns a list of allocation entries
    """
    allocation_data = get_department_allocation_data(main_department, company)
    
    if not allocation_data:
        return [{"department": main_department, "amount": amount}]
    
    allocated_entries = []
    
    for allocation in allocation_data["allocations"]:
        allocated_amount = flt((flt(amount) * flt(allocation["percentage"])) / 100, 2)
        allocated_entries.append({
            "department": allocation["department"],
            "amount": allocated_amount,
            "percentage": allocation["percentage"]
        })
    
    return allocated_entries

def validate_department_has_allocation(department, company=None):
    """Check if a department has allocation rules defined"""
    try:
        filters = {"main_department": department}
        if company:
            filters["company"] = company
        
        return frappe.db.exists("Department Cost Allocation", filters)
    except Exception:
        return False

@frappe.whitelist()
def get_department_allocation_preview(main_department, amount, company=None):
    """
    Get preview of department allocation for given amount
    Used in client-side to show allocation preview
    """
    try:
        amount = flt(amount) if amount else 0
        allocations = allocate_department_cost(main_department, amount, company)
        
        return {
            "success": True,
            "allocations": allocations,
            "has_allocation": len(allocations) > 1
        }
    except Exception as e:
        frappe.log_error(f"Error in get_department_allocation_preview: {str(e)}", "Department Allocation Preview Error")
        return {
            "success": False,
            "message": str(e)
        }

# ================================
# SIMULTANEOUS ALLOCATION FUNCTIONS
# ================================

def get_combined_allocation_data(project, department, amount, company=None):
    """
    Get combined allocation data for both project and department
    This handles the complex scenario where both project and department have allocation rules
    """
    project_allocations = []
    department_allocations = []
    
    # Get project allocations
    if project and validate_project_has_allocation(project, company):
        project_data = allocate_project_cost(project, amount, company)
        if len(project_data) > 1:  # Has allocation rules
            project_allocations = project_data
    
    # Get department allocations  
    if department and validate_department_has_allocation(department, company):
        dept_data = allocate_department_cost(department, amount, company)
        if len(dept_data) > 1:  # Has allocation rules
            department_allocations = dept_data
    
    return {
        "project_allocations": project_allocations,
        "department_allocations": department_allocations,
        "has_project_allocation": len(project_allocations) > 0,
        "has_department_allocation": len(department_allocations) > 0
    }

def create_allocation_combinations(project_allocations, department_allocations, original_amount):
    """
    Create all combinations of project and department allocations
    
    Example:
    Projects: A(60%), B(40%)
    Departments: X(70%), Y(30%)
    
    Result:
    A+X, A+Y, B+X, B+Y with appropriate amounts
    """
    combinations = []
    
    # If both have allocations, create combinations
    if project_allocations and department_allocations:
        for proj_alloc in project_allocations:
            for dept_alloc in department_allocations:
                # Calculate combined percentage: (proj% * dept%) / 100
                combined_percentage = (proj_alloc["percentage"] * dept_alloc["percentage"]) / 100
                combined_amount = flt((original_amount * combined_percentage) / 100, 2)
                
                combinations.append({
                    "project": proj_alloc["project"],
                    "department": dept_alloc["department"],
                    "amount": combined_amount,
                    "project_percentage": proj_alloc["percentage"],
                    "department_percentage": dept_alloc["percentage"],
                    "combined_percentage": combined_percentage,
                    "allocation_type": "both"
                })
    
    # If only project has allocations
    elif project_allocations and not department_allocations:
        for proj_alloc in project_allocations:
            combinations.append({
                "project": proj_alloc["project"],
                "department": None,
                "amount": proj_alloc["amount"],
                "project_percentage": proj_alloc["percentage"],
                "department_percentage": None,
                "combined_percentage": proj_alloc["percentage"],
                "allocation_type": "project_only"
            })
    
    # If only department has allocations
    elif department_allocations and not project_allocations:
        for dept_alloc in department_allocations:
            combinations.append({
                "project": None,
                "department": dept_alloc["department"],
                "amount": dept_alloc["amount"],
                "project_percentage": None,
                "department_percentage": dept_alloc["percentage"],
                "combined_percentage": dept_alloc["percentage"],
                "allocation_type": "department_only"
            })
    
    return combinations

@frappe.whitelist()
def get_combined_allocation_preview(project=None, department=None, amount=0, company=None):
    """
    Get preview of combined project and department allocation
    Used in client-side to show allocation preview
    """
    try:
        amount = flt(amount) if amount else 0
        
        # Get allocation data
        allocation_data = get_combined_allocation_data(project, department, amount, company)
        
        # Create combinations
        combinations = create_allocation_combinations(
            allocation_data["project_allocations"],
            allocation_data["department_allocations"], 
            amount
        )
        
        return {
            "success": True,
            "has_allocation": len(combinations) > 1 or (len(combinations) == 1 and combinations[0]["allocation_type"] != "none"),
            "combinations": combinations,
            "total_combinations": len(combinations),
            "project_allocations": allocation_data["project_allocations"],
            "department_allocations": allocation_data["department_allocations"],
            "has_project_allocation": allocation_data["has_project_allocation"],
            "has_department_allocation": allocation_data["has_department_allocation"]
        }
        
    except Exception as e:
        frappe.log_error(f"Error in get_combined_allocation_preview: {str(e)}", "Combined Allocation Preview Error")
        return {
            "success": False,
            "message": str(e)
        }

# ================================
# TRANSACTION PROCESSING FUNCTIONS
# ================================

def get_department_field_name(doc):
    """
    Get the department field name for the document
    Since Department is an Accounting Dimension, it might be named differently
    """
    # Common department field names in ERPNext
    possible_fields = ['department', 'custom_department', 'cost_center']
    
    # Check document level fields
    if hasattr(doc, 'meta'):
        for field in possible_fields:
            if doc.meta.has_field(field):
                field_doc = doc.meta.get_field(field)
                if field_doc and field_doc.options == "Department":
                    return field
    
    # For child tables (like Journal Entry Account)
    if doc.doctype == "Journal Entry" and doc.accounts:
        for field in possible_fields:
            if hasattr(doc.accounts[0], field):
                # Additional check: verify it's a department field
                try:
                    # Try to get the field definition from child table
                    child_meta = frappe.get_meta("Journal Entry Account")
                    field_doc = child_meta.get_field(field)
                    if field_doc and field_doc.options == "Department":
                        return field
                except:
                    pass
                # If we can't verify, but field exists, use it as fallback
                if field in possible_fields:
                    return field
    
    # Check Purchase Invoice Items
    if doc.doctype == "Purchase Invoice" and doc.items:
        for field in possible_fields:
            if hasattr(doc.items[0], field):
                return field
    
    # Default fallback
    return 'department'

def allocate_costs_in_transaction(doc, method=None):
    """
    Main function to allocate both project and department costs in transactions
    This is called by hooks.py when documents are saved
    """
    try:
        if doc.doctype == "Journal Entry":
            allocate_costs_in_journal_entry(doc)
        elif doc.doctype == "Purchase Invoice":
            allocate_costs_in_purchase_invoice(doc)
        elif doc.doctype == "Expense Claim":
            allocate_costs_in_expense_claim(doc)
            
    except Exception as e:
        frappe.log_error(f"Error in cost allocation for {doc.doctype}: {str(e)}", "Cost Allocation Error")
        # Don't throw error to avoid blocking the transaction
        frappe.msgprint(f"Warning: Cost allocation failed - {str(e)}", alert=True, indicator="orange")

def allocate_costs_in_journal_entry(doc):
    """
    Allocate both project and department costs in journal entry
    This handles the complex logic of simultaneous allocation
    """
    if not doc.accounts:
        return
    
    new_accounts = []
    rows_to_remove = []
    department_field = get_department_field_name(doc)
    
    for idx, account_row in enumerate(doc.accounts):
        # Get project and department values
        project = getattr(account_row, 'project', None)
        department = getattr(account_row, department_field, None) if department_field else None
        
        # Check if either has allocation rules
        has_project_allocation = project and validate_project_has_allocation(project, doc.company)
        has_department_allocation = department and validate_department_has_allocation(department, doc.company)
        
        if has_project_allocation or has_department_allocation:
            amount = flt(account_row.debit_in_account_currency or account_row.credit_in_account_currency or 0)
            
            if amount <= 0:
                continue
            
            # Get combined allocation data
            allocation_data = get_combined_allocation_data(project, department, amount, doc.company)
            
            # Create combinations
            combinations = create_allocation_combinations(
                allocation_data["project_allocations"],
                allocation_data["department_allocations"],
                amount
            )
            
            # If we have combinations (more than just the original), create new rows
            if len(combinations) > 1 or (len(combinations) == 1 and combinations[0]["allocation_type"] != "none"):
                # Mark original row for removal
                rows_to_remove.append(idx)
                
                # Create new rows for each combination
                for combination in combinations:
                    new_row = account_row.as_dict()
                    
                    # Set project field
                    if combination["project"]:
                        new_row['project'] = combination["project"]
                    elif 'project' in new_row:
                        new_row['project'] = None
                    
                    # Set department field
                    if combination["department"] and department_field:
                        new_row[department_field] = combination["department"]
                    elif department_field in new_row:
                        new_row[department_field] = None
                    
                    # Allocate the amount
                    if account_row.debit_in_account_currency:
                        new_row['debit_in_account_currency'] = combination["amount"]
                        new_row['debit'] = combination["amount"]
                    if account_row.credit_in_account_currency:
                        new_row['credit_in_account_currency'] = combination["amount"]
                        new_row['credit'] = combination["amount"]
                    
                    # Add reference to original allocation
                    original_remark = new_row.get('user_remark', '') or ""
                    allocation_info = []
                    
                    if combination["allocation_type"] == "both":
                        allocation_info.append(f"Project: {project}→{combination['project']} ({combination['project_percentage']}%)")
                        allocation_info.append(f"Dept: {department}→{combination['department']} ({combination['department_percentage']}%)")
                    elif combination["allocation_type"] == "project_only":
                        allocation_info.append(f"Project: {project}→{combination['project']} ({combination['project_percentage']}%)")
                    elif combination["allocation_type"] == "department_only":
                        allocation_info.append(f"Dept: {department}→{combination['department']} ({combination['department_percentage']}%)")
                    
                    allocation_remark = " | ".join(allocation_info)
                    new_row['user_remark'] = f"{original_remark} [{allocation_remark}]".strip()
                    
                    new_accounts.append(new_row)
    
    # Remove original rows (in reverse order to maintain indices)
    for idx in sorted(rows_to_remove, reverse=True):
        doc.accounts.pop(idx)
    
    # Add new allocated rows
    for new_account in new_accounts:
        # Remove fields that shouldn't be copied
        fields_to_remove = ['name', 'creation', 'modified', 'modified_by', 'owner', 'docstatus', 'idx', 'parent', 'parentfield', 'parenttype']
        for field in fields_to_remove:
            new_account.pop(field, None)
        
        doc.append("accounts", new_account)

def allocate_costs_in_purchase_invoice(doc):
    """Allocate both project and department costs in purchase invoice"""
    if not doc.items:
        return
    
    new_items = []
    rows_to_remove = []
    department_field = get_department_field_name(doc)
    
    for idx, item_row in enumerate(doc.items):
        # Get project and department values
        project = getattr(item_row, 'project', None)
        department = getattr(item_row, department_field, None) if department_field else None
        
        # Check if either has allocation rules
        has_project_allocation = project and validate_project_has_allocation(project, doc.company)
        has_department_allocation = department and validate_department_has_allocation(department, doc.company)
        
        if has_project_allocation or has_department_allocation:
            amount = flt(item_row.amount)
            
            if amount <= 0:
                continue
            
            # Get combined allocation data
            allocation_data = get_combined_allocation_data(project, department, amount, doc.company)
            
            # Create combinations
            combinations = create_allocation_combinations(
                allocation_data["project_allocations"],
                allocation_data["department_allocations"],
                amount
            )
            
            # If we have combinations, create new rows
            if len(combinations) > 1 or (len(combinations) == 1 and combinations[0]["allocation_type"] != "none"):
                # Mark original row for removal
                rows_to_remove.append(idx)
                
                # Create new rows for each combination
                for combination in combinations:
                    new_row = item_row.as_dict()
                    
                    # Set project field
                    if combination["project"]:
                        new_row['project'] = combination["project"]
                    elif 'project' in new_row:
                        new_row['project'] = None
                    
                    # Set department field  
                    if combination["department"] and department_field:
                        new_row[department_field] = combination["department"]
                    elif department_field in new_row:
                        new_row[department_field] = None
                    
                    # Calculate proportional quantity and rate
                    allocation_ratio = combination["combined_percentage"] / 100
                    new_row['qty'] = flt(item_row.qty * allocation_ratio, 2)
                    new_row['amount'] = combination["amount"]
                    
                    if new_row['qty'] > 0:
                        new_row['rate'] = flt(combination["amount"] / new_row['qty'], 2)
                    
                    # Add reference
                    original_desc = new_row.get('description', '') or ""
                    allocation_info = []
                    
                    if combination["allocation_type"] == "both":
                        allocation_info.append(f"P:{project}→{combination['project']}({combination['project_percentage']}%)")
                        allocation_info.append(f"D:{department}→{combination['department']}({combination['department_percentage']}%)")
                    elif combination["allocation_type"] == "project_only":
                        allocation_info.append(f"P:{project}→{combination['project']}({combination['project_percentage']}%)")
                    elif combination["allocation_type"] == "department_only":
                        allocation_info.append(f"D:{department}→{combination['department']}({combination['department_percentage']}%)")
                    
                    allocation_desc = "|".join(allocation_info)
                    new_row['description'] = f"{original_desc} [{allocation_desc}]".strip()
                    
                    new_items.append(new_row)
    
    # Remove original rows (in reverse order to maintain indices)
    for idx in sorted(rows_to_remove, reverse=True):
        doc.items.pop(idx)
    
    # Add new allocated rows
    for new_item in new_items:
        # Remove fields that shouldn't be copied
        fields_to_remove = ['name', 'creation', 'modified', 'modified_by', 'owner', 'docstatus', 'idx', 'parent', 'parentfield', 'parenttype']
        for field in fields_to_remove:
            new_item.pop(field, None)
        
        doc.append("items", new_item)

def allocate_costs_in_expense_claim(doc):
    """Allocate both project and department costs in expense claim"""
    if not doc.expenses:
        return
    
    new_expenses = []
    rows_to_remove = []
    department_field = get_department_field_name(doc)
    
    for idx, expense_row in enumerate(doc.expenses):
        # Get project and department values
        project = getattr(expense_row, 'project', None)
        department = getattr(expense_row, department_field, None) if department_field else None
        
        # Check if either has allocation rules
        has_project_allocation = project and validate_project_has_allocation(project, doc.company)
        has_department_allocation = department and validate_department_has_allocation(department, doc.company)
        
        if has_project_allocation or has_department_allocation:
            amount = flt(expense_row.amount)
            
            if amount <= 0:
                continue
            
            # Get combined allocation data
            allocation_data = get_combined_allocation_data(project, department, amount, doc.company)
            
            # Create combinations
            combinations = create_allocation_combinations(
                allocation_data["project_allocations"],
                allocation_data["department_allocations"],
                amount
            )
            
            # If we have combinations, create new rows
            if len(combinations) > 1 or (len(combinations) == 1 and combinations[0]["allocation_type"] != "none"):
                # Mark original row for removal
                rows_to_remove.append(idx)
                
                # Create new rows for each combination
                for combination in combinations:
                    new_row = expense_row.as_dict()
                    
                    # Set project field
                    if combination["project"]:
                        new_row['project'] = combination["project"]
                    elif 'project' in new_row:
                        new_row['project'] = None
                    
                    # Set department field
                    if combination["department"] and department_field:
                        new_row[department_field] = combination["department"]
                    elif department_field in new_row:
                        new_row[department_field] = None
                    
                    new_row['amount'] = combination["amount"]
                    new_row['sanctioned_amount'] = combination["amount"]
                    
                    # Add reference
                    original_desc = new_row.get('description', '') or ""
                    allocation_info = []
                    
                    if combination["allocation_type"] == "both":
                        allocation_info.append(f"P:{project}→{combination['project']}({combination['project_percentage']}%)")
                        allocation_info.append(f"D:{department}→{combination['department']}({combination['department_percentage']}%)")
                    elif combination["allocation_type"] == "project_only":
                        allocation_info.append(f"P:{project}→{combination['project']}({combination['project_percentage']}%)")
                    elif combination["allocation_type"] == "department_only":
                        allocation_info.append(f"D:{department}→{combination['department']}({combination['department_percentage']}%)")
                    
                    allocation_desc = "|".join(allocation_info)
                    new_row['description'] = f"{original_desc} [{allocation_desc}]".strip()
                    
                    new_expenses.append(new_row)
    
    # Remove original rows (in reverse order to maintain indices)
    for idx in sorted(rows_to_remove, reverse=True):
        doc.expenses.pop(idx)
    
    # Add new allocated rows
    for new_expense in new_expenses:
        # Remove fields that shouldn't be copied
        fields_to_remove = ['name', 'creation', 'modified', 'modified_by', 'owner', 'docstatus', 'idx', 'parent', 'parentfield', 'parenttype']
        for field in fields_to_remove:
            new_expense.pop(field, None)
        
        doc.append("expenses", new_expense)

# ================================
# VALIDATION AND UTILITY FUNCTIONS
# ================================

def validate_allocated_amounts(doc, method=None):
    """Validate allocated amounts before submit"""
    try:
        # This function can be used to add additional validations
        # before submitting documents with allocated projects/departments
        pass
    except Exception as e:
        frappe.log_error(f"Error in validate_allocated_amounts: {str(e)}", "Allocation Validation Error")

@frappe.whitelist()
def get_allocation_summary_for_entity(entity_type, entity_name, from_date=None, to_date=None):
    """
    Get allocation summary for reporting purposes
    entity_type: 'project' or 'department'
    entity_name: name of the project or department
    """
    try:
        conditions = ""
        if from_date:
            conditions += f" AND posting_date >= '{from_date}'"
        if to_date:
            conditions += f" AND posting_date <= '{to_date}'"
        
        if entity_type == "project":
            # Get Journal Entry allocations
            je_data = frappe.db.sql(f"""
                SELECT 
                    jea.project,
                    SUM(jea.debit_in_account_currency) as total_debit,
                    SUM(jea.credit_in_account_currency) as total_credit,
                    COUNT(*) as entry_count
                FROM `tabJournal Entry Account` jea
                INNER JOIN `tabJournal Entry` je ON je.name = jea.parent
                WHERE jea.project = '{entity_name}' 
                AND je.docstatus = 1
                {conditions}
                GROUP BY jea.project
            """, as_dict=True)
            
            return {
                "success": True,
                "entity_type": entity_type,
                "entity_name": entity_name,
                "journal_entries": je_data
            }
        
        elif entity_type == "department":
            # This would need to be adapted based on your department field name
            department_field = "department"  # or custom_department
            
            dept_data = frappe.db.sql(f"""
                SELECT 
                    jea.{department_field} as department,
                    SUM(jea.debit_in_account_currency) as total_debit,
                    SUM(jea.credit_in_account_currency) as total_credit,
                    COUNT(*) as entry_count
                FROM `tabJournal Entry Account` jea
                INNER JOIN `tabJournal Entry` je ON je.name = jea.parent
                WHERE jea.{department_field} = '{entity_name}' 
                AND je.docstatus = 1
                {conditions}
                GROUP BY jea.{department_field}
            """, as_dict=True)
            
            return {
                "success": True,
                "entity_type": entity_type,
                "entity_name": entity_name,
                "journal_entries": dept_data
            }
        
    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }