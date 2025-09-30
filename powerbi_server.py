#!/usr/bin/env python3
"""
PowerBI MCP Server - Fixed with Correct PBIXRay API
Integrates with Claude Desktop as an Extension
"""

import os
import json
import zipfile
import tempfile
import shutil
import logging
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import traceback
import pandas as pd

# Official MCP imports - NO third-party MCP libraries
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import mcp.types as types

# PowerBI analysis
try:
    import pbixray
    PBIXRAY_AVAILABLE = True
except ImportError:
    PBIXRAY_AVAILABLE = False
    print("Warning: pbixray not installed. Some features will be limited.")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('powerbi_mcp.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class PowerBIConfig:
    """Configuration management"""
    
    def __init__(self):
        self.config_file = Path(__file__).parent / "config.json"
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        default_config = {
            "allowed_paths": [str(Path.home() / "Downloads")],
            "max_file_size_mb": 500,
            "max_sample_rows": 1000,
            "temp_cleanup": True
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
                logger.info(f"Loaded config from {self.config_file}")
            except Exception as e:
                logger.warning(f"Failed to load config: {e}, using defaults")
        else:
            # Create default config file
            self.save_config(default_config)
        
        return default_config
    
    def save_config(self, config: Dict[str, Any]):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
            logger.info(f"Saved config to {self.config_file}")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    def is_path_allowed(self, file_path: str) -> bool:
        """Check if file path is in allowed directories"""
        file_path = Path(file_path).resolve()
        for allowed_path in self.config["allowed_paths"]:
            allowed_path = Path(allowed_path).resolve()
            try:
                file_path.relative_to(allowed_path)
                return True
            except ValueError:
                continue
        return False

class PowerBIAnalyzer:
    """PowerBI file analyzer with proper resource management"""
    
    def __init__(self, config: PowerBIConfig):
        self.config = config
        self.current_file: Optional[Path] = None
        self.current_model = None
        self.extracted_path: Optional[str] = None
        self.file_info: Dict[str, Any] = {}
        self.temp_dirs: List[str] = []
    
    async def cleanup_resources(self):
        """Clean up all temporary resources"""
        for temp_dir in self.temp_dirs[:]:  # Copy list to avoid modification during iteration
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    logger.info(f"Cleaned up: {temp_dir}")
                self.temp_dirs.remove(temp_dir)
            except Exception as e:
                logger.error(f"Cleanup failed for {temp_dir}: {e}")
        
        self.current_model = None
        self.extracted_path = None
    
    async def validate_file(self, file_path: str) -> Dict[str, Any]:
        """Validate file access and properties"""
        try:
            file_path = Path(file_path).resolve()
            
            # Security check - allowed paths
            if not self.config.is_path_allowed(str(file_path)):
                return {
                    "valid": False,
                    "error": f"File access denied. Allowed paths: {self.config.config['allowed_paths']}"
                }
            
            # Existence check
            if not file_path.exists():
                return {"valid": False, "error": "File not found"}
            
            # File type check
            if file_path.suffix.lower() not in ['.pbix', '.pbip']:
                return {"valid": False, "error": "File must be .pbix or .pbip"}
            
            # Size check
            file_size = file_path.stat().st_size
            max_size = self.config.config["max_file_size_mb"] * 1024 * 1024
            if file_size > max_size:
                return {
                    "valid": False, 
                    "error": f"File too large: {file_size/(1024*1024):.1f}MB > {self.config.config['max_file_size_mb']}MB"
                }
            
            return {"valid": True, "path": file_path, "size": file_size}
            
        except Exception as e:
            return {"valid": False, "error": f"Validation error: {str(e)}"}
    
    async def load_file(self, file_path: str) -> Dict[str, Any]:
        """Load PowerBI file with proper error handling"""
        try:
            # Clean up previous resources
            await self.cleanup_resources()
            
            # Validate file
            validation = await self.validate_file(file_path)
            if not validation["valid"]:
                return {"success": False, "error": validation["error"]}
            
            file_path = validation["path"]
            self.current_file = file_path
            
            # Handle different file types
            if file_path.suffix.lower() == '.pbix':
                # Extract PBIX file
                self.extracted_path = tempfile.mkdtemp(prefix="powerbi_mcp_")
                self.temp_dirs.append(self.extracted_path)
                
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(self.extracted_path)
                    logger.info(f"Extracted PBIX to: {self.extracted_path}")
            else:  # .pbip
                self.extracted_path = str(file_path.parent)
            
            # Try loading with pbixray - FIXED: Use correct PBIXRay initialization
            if PBIXRAY_AVAILABLE:
                try:
                    self.current_model = pbixray.PBIXRay(str(file_path))
                    logger.info("Successfully loaded with PBIXRay")
                except Exception as e:
                    logger.warning(f"PBIXRay failed: {e}")
                    self.current_model = None
            
            # Collect file information
            stat = file_path.stat()
            self.file_info = {
                'file_path': str(file_path),
                'file_name': file_path.name,
                'file_size': stat.st_size,
                'file_type': file_path.suffix.lower(),
                'modified_time': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'loaded_at': datetime.now().isoformat(),
                'pbixray_available': PBIXRAY_AVAILABLE,
                'pbixray_loaded': self.current_model is not None
            }
            
            return {"success": True, "file_info": self.file_info}
            
        except Exception as e:
            logger.error(f"Load error: {e}")
            logger.error(traceback.format_exc())
            return {"success": False, "error": str(e)}
    
    async def get_data_model(self) -> Dict[str, Any]:
        """Extract data model information - FIXED: Use correct PBIXRay properties"""
        if not self.current_file:
            return {"success": False, "error": "No file loaded"}
        
        try:
            model_info = {
                "success": True,
                "pbixray_available": self.current_model is not None,
                "tables": [],
                "dax_measures": [],
                "relationships": [],
                "dax_tables": [],
                "dax_columns": [],
                "schema": [],
                "statistics": []
            }
            
            if self.current_model:
                # FIXED: Use properties instead of methods
                try:
                    # Get tables - property access
                    model_info["tables"] = self.current_model.tables
                    logger.info(f"Found {len(model_info['tables'])} tables")
                except Exception as e:
                    logger.warning(f"Failed to get tables: {e}")
                    model_info["tables"] = []
                
                try:
                    # Get DAX measures - property access, returns DataFrame
                    dax_measures_df = self.current_model.dax_measures
                    if isinstance(dax_measures_df, pd.DataFrame) and not dax_measures_df.empty:
                        model_info["dax_measures"] = dax_measures_df.to_dict('records')
                    else:
                        model_info["dax_measures"] = []
                    logger.info(f"Found {len(model_info['dax_measures'])} DAX measures")
                except Exception as e:
                    logger.warning(f"Failed to get DAX measures: {e}")
                    model_info["dax_measures"] = []
                
                try:
                    # Get relationships - property access, returns DataFrame
                    relationships_df = self.current_model.relationships
                    if isinstance(relationships_df, pd.DataFrame) and not relationships_df.empty:
                        model_info["relationships"] = relationships_df.to_dict('records')
                    else:
                        model_info["relationships"] = []
                    logger.info(f"Found {len(model_info['relationships'])} relationships")
                except Exception as e:
                    logger.warning(f"Failed to get relationships: {e}")
                    model_info["relationships"] = []
                
                try:
                    # Get DAX tables - property access
                    dax_tables_df = self.current_model.dax_tables
                    if isinstance(dax_tables_df, pd.DataFrame) and not dax_tables_df.empty:
                        model_info["dax_tables"] = dax_tables_df.to_dict('records')
                    else:
                        model_info["dax_tables"] = []
                    logger.info(f"Found {len(model_info['dax_tables'])} DAX calculated tables")
                except Exception as e:
                    logger.warning(f"Failed to get DAX tables: {e}")
                    model_info["dax_tables"] = []
                
                try:
                    # Get DAX columns - property access
                    dax_columns_df = self.current_model.dax_columns
                    if isinstance(dax_columns_df, pd.DataFrame) and not dax_columns_df.empty:
                        model_info["dax_columns"] = dax_columns_df.to_dict('records')
                    else:
                        model_info["dax_columns"] = []
                    logger.info(f"Found {len(model_info['dax_columns'])} DAX calculated columns")
                except Exception as e:
                    logger.warning(f"Failed to get DAX columns: {e}")
                    model_info["dax_columns"] = []
                
                try:
                    # Get schema - property access
                    schema_df = self.current_model.schema
                    if isinstance(schema_df, pd.DataFrame) and not schema_df.empty:
                        model_info["schema"] = schema_df.to_dict('records')
                    else:
                        model_info["schema"] = []
                    logger.info(f"Found schema with {len(model_info['schema'])} entries")
                except Exception as e:
                    logger.warning(f"Failed to get schema: {e}")
                    model_info["schema"] = []
            
            return model_info
            
        except Exception as e:
            logger.error(f"Data model error: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_table_info(self, table_name: Optional[str] = None) -> Dict[str, Any]:
        """Get table information with column details - FIXED: Use correct PBIXRay API"""
        if not self.current_model:
            return {"success": False, "error": "PBIXRay required for table analysis"}
        
        try:
            if table_name:
                # FIXED: Use get_table method for specific table content
                try:
                    table_content = self.current_model.get_table(table_name)
                    if isinstance(table_content, pd.DataFrame):
                        # Limit rows for performance
                        max_rows = min(self.config.config["max_sample_rows"], len(table_content))
                        sample_content = table_content.head(max_rows)
                        
                        return {
                            "success": True,
                            "table_name": table_name,
                            "total_rows": len(table_content),
                            "sample_rows": max_rows,
                            "columns": list(table_content.columns),
                            "column_count": len(table_content.columns),
                            "sample_data": sample_content.to_dict('records') if max_rows > 0 else []
                        }
                    else:
                        return {"success": False, "error": f"Unable to retrieve table '{table_name}' content"}
                except Exception as e:
                    return {"success": False, "error": f"Error retrieving table '{table_name}': {str(e)}"}
            else:
                # Get all tables info from schema
                try:
                    schema_df = self.current_model.schema
                    tables_list = self.current_model.tables
                    
                    table_details = []
                    
                    # Group schema by table name
                    if isinstance(schema_df, pd.DataFrame) and not schema_df.empty:
                        schema_grouped = schema_df.groupby('TableName') if 'TableName' in schema_df.columns else {}
                        
                        for table in tables_list:
                            try:
                                if hasattr(schema_grouped, 'get_group'):
                                    table_schema = schema_grouped.get_group(table)
                                    columns_info = table_schema[['ColumnName', 'PandasDataType']].to_dict('records') if 'ColumnName' in table_schema.columns else []
                                else:
                                    columns_info = []
                                
                                table_details.append({
                                    "name": table,
                                    "column_count": len(columns_info),
                                    "columns": columns_info[:10] if len(columns_info) > 10 else columns_info  # First 10 columns
                                })
                            except Exception as e:
                                table_details.append({
                                    "name": table,
                                    "error": str(e)
                                })
                    else:
                        # Fallback: just list table names
                        for table in tables_list:
                            table_details.append({
                                "name": table,
                                "column_count": "unknown",
                                "columns": []
                            })
                    
                    return {
                        "success": True,
                        "tables": table_details,
                        "total_tables": len(tables_list)
                    }
                except Exception as e:
                    return {"success": False, "error": f"Error retrieving tables info: {str(e)}"}
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_power_query_info(self) -> Dict[str, Any]:
        """Get Power Query M code information - NEW: Added PBIXRay power query support"""
        if not self.current_model:
            return {"success": False, "error": "PBIXRay required for Power Query analysis"}
        
        try:
            power_query_df = self.current_model.power_query
            m_parameters_df = self.current_model.m_parameters
            
            result = {
                "success": True,
                "power_query": [],
                "m_parameters": []
            }
            
            if isinstance(power_query_df, pd.DataFrame) and not power_query_df.empty:
                result["power_query"] = power_query_df.to_dict('records')
            
            if isinstance(m_parameters_df, pd.DataFrame) and not m_parameters_df.empty:
                result["m_parameters"] = m_parameters_df.to_dict('records')
            
            return result
            
        except Exception as e:
            logger.error(f"Power Query error: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_model_metadata(self) -> Dict[str, Any]:
        """Get model metadata and statistics - NEW: Added comprehensive metadata"""
        if not self.current_model:
            return {"success": False, "error": "PBIXRay required for metadata analysis"}
        
        try:
            result = {
                "success": True,
                "metadata": {},
                "size": 0,
                "statistics": []
            }
            
            # Get metadata
            try:
                metadata = self.current_model.metadata
                if isinstance(metadata, pd.DataFrame) and not metadata.empty:
                    result["metadata"] = metadata.to_dict('records')
                elif metadata:
                    result["metadata"] = metadata
            except Exception as e:
                logger.warning(f"Failed to get metadata: {e}")
            
            # Get model size
            try:
                result["size"] = self.current_model.size
            except Exception as e:
                logger.warning(f"Failed to get model size: {e}")
            
            # Get statistics
            try:
                statistics_df = self.current_model.statistics
                if isinstance(statistics_df, pd.DataFrame) and not statistics_df.empty:
                    result["statistics"] = statistics_df.to_dict('records')
            except Exception as e:
                logger.warning(f"Failed to get statistics: {e}")
            
            return result
            
        except Exception as e:
            logger.error(f"Metadata error: {e}")
            return {"success": False, "error": str(e)}

# Initialize components
config = PowerBIConfig()
analyzer = PowerBIAnalyzer(config)
server = Server("powerbi-analyzer")

# Tool definitions with proper schemas
@server.list_tools()
async def list_tools() -> List[Tool]:
    """List all available tools"""
    return [
        Tool(
            name="load_powerbi_file",
            description="Load and analyze a PowerBI file (.pbix or .pbip) from allowed directories",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Full path to the PowerBI file"
                    }
                },
                "required": ["file_path"]
            }
        ),
        Tool(
            name="get_file_info",
            description="Get basic information about the currently loaded PowerBI file",
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        ),
        Tool(
            name="get_data_model",
            description="Get comprehensive data model information including tables, measures, and relationships",
            inputSchema={
                "type": "object", 
                "properties": {},
                "additionalProperties": False
            }
        ),
        Tool(
            name="get_table_info",
            description="Get detailed information about tables and columns with sample data",
            inputSchema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Optional: specific table name to analyze"
                    }
                },
                "additionalProperties": False
            }
        ),
        Tool(
            name="get_power_query_info",
            description="Get Power Query M code and parameters information",
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        ),
        Tool(
            name="get_model_metadata",
            description="Get comprehensive model metadata, size, and statistics",
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        ),
        Tool(
            name="get_config",
            description="Show current server configuration and allowed paths",
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        )
    ]

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> List[TextContent]:
    """Handle tool calls with proper error handling"""
    try:
        logger.info(f"Tool called: {name} with args: {arguments}")
        
        if name == "load_powerbi_file":
            file_path = arguments.get("file_path", "")
            if not file_path:
                return [TextContent(type="text", text="❌ **Error:** file_path is required")]
            
            result = await analyzer.load_file(file_path)
            
            if result["success"]:
                info = result["file_info"]
                response = f"""✅ **PowerBI File Loaded Successfully!**

📄 **File Information:**
• **Name:** {info['file_name']}
• **Type:** {info['file_type'].upper()}
• **Size:** {info['file_size']:,} bytes ({info['file_size']/(1024*1024):.2f} MB)
• **Modified:** {info['modified_time']}
• **Loaded:** {info['loaded_at']}

🔧 **Analysis Capabilities:**
• **PBIXRay Available:** {'✅ Yes' if info['pbixray_available'] else '❌ No'}
• **PBIXRay Loaded:** {'✅ Yes' if info['pbixray_loaded'] else '❌ No'}

🎯 **Next Steps:**
• Use `get_data_model()` to analyze the data model
• Use `get_table_info()` to explore tables and columns
• Use `get_power_query_info()` to see M code and parameters
• Use `get_model_metadata()` for comprehensive metadata"""
            else:
                response = f"❌ **Error Loading File:** {result['error']}"
                
        elif name == "get_file_info":
            if not analyzer.current_file:
                response = "❌ **No file loaded.** Use `load_powerbi_file()` first."
            else:
                info = analyzer.file_info
                response = f"""📋 **PowerBI File Information**

📄 **File Details:**
• **Filename:** {info['file_name']}
• **Full Path:** {info['file_path']}
• **Type:** {info['file_type'].upper()}
• **Size:** {info['file_size']:,} bytes ({info['file_size']/(1024*1024):.2f} MB)
• **Last Modified:** {info['modified_time']}
• **Loaded At:** {info['loaded_at']}

🔧 **Analysis Status:**
• **PBIXRay Available:** {'Yes' if info['pbixray_available'] else 'No'}
• **PBIXRay Loaded:** {'Yes' if info['pbixray_loaded'] else 'No'}

💡 **Tip:** Use `get_data_model()` for comprehensive analysis."""
                
        elif name == "get_data_model":
            result = await analyzer.get_data_model()
            
            if result["success"]:
                response = f"""📊 **Data Model Analysis**

🔧 **Analysis Method:** {'PBIXRay Properties' if result['pbixray_available'] else 'Limited'}

"""
                if result["pbixray_available"]:
                    tables = result.get("tables", [])
                    dax_measures = result.get("dax_measures", [])
                    relationships = result.get("relationships", [])
                    dax_tables = result.get("dax_tables", [])
                    dax_columns = result.get("dax_columns", [])
                    
                    response += f"""📋 **Tables ({len(tables)}):**"""
                    if tables:
                        response += "\n"
                        for i, table in enumerate(tables[:15], 1):
                            response += f"   {i:2d}. {table}\n"
                        if len(tables) > 15:
                            response += f"   ... and {len(tables) - 15} more tables\n"
                    else:
                        response += " None found\n"
                    
                    response += f"""
📏 **DAX Measures ({len(dax_measures)}):**"""
                    if dax_measures:
                        response += "\n"
                        for i, measure in enumerate(dax_measures[:10], 1):
                            measure_name = measure.get('Name', measure.get('name', 'Unknown'))
                            table_name = measure.get('TableName', measure.get('table_name', ''))
                            response += f"   {i:2d}. **{measure_name}**{f' ({table_name})' if table_name else ''}\n"
                        if len(dax_measures) > 10:
                            response += f"   ... and {len(dax_measures) - 10} more measures\n"
                    else:
                        response += " None found\n"
                    
                    response += f"""
🔗 **Relationships:** {len(relationships)} found
🧮 **Calculated Tables:** {len(dax_tables)} found
📊 **Calculated Columns:** {len(dax_columns)} found

💡 **Next:** Use `get_table_info("TableName")` for detailed table analysis"""
                else:
                    response += "⚠️ **Limited analysis available** (PBIXRay not loaded)"
                    
            else:
                response = f"❌ **Error:** {result['error']}"
                
        elif name == "get_table_info":
            table_name = arguments.get("table_name")
            result = await analyzer.get_table_info(table_name)
            
            if result["success"]:
                if table_name:
                    # Specific table with sample data
                    response = f"""📋 **Table Analysis: {result['table_name']}**

📊 **Overview:**
• **Total Rows:** {result.get('total_rows', 'Unknown'):,}
• **Sample Rows:** {result.get('sample_rows', 0):,}
• **Columns:** {result['column_count']}

📏 **Column Details:**
"""
                    columns = result.get('columns', [])
                    for i, col in enumerate(columns[:25], 1):
                        response += f"   {i:2d}. **{col}**\n"
                    
                    if len(columns) > 25:
                        response += f"\n... and {len(columns) - 25} more columns"
                    
                    # Show sample data if available
                    sample_data = result.get('sample_data', [])
                    if sample_data and len(sample_data) > 0:
                        response += f"\n\n📋 **Sample Data (First {len(sample_data)} rows):**\n"
                        # Show first few rows in a readable format
                        for i, row in enumerate(sample_data[:3], 1):
                            response += f"\n**Row {i}:**\n"
                            for col, value in list(row.items())[:5]:  # First 5 columns
                                response += f"   • {col}: {value}\n"
                            if len(row) > 5:
                                response += f"   ... and {len(row) - 5} more columns\n"
                        
                        if len(sample_data) > 3:
                            response += f"\n... and {len(sample_data) - 3} more rows"
                else:
                    # All tables
                    response = f"""📋 **All Tables Summary**

📊 **Total Tables:** {result['total_tables']}

"""
                    for table in result['tables']:
                        if 'error' in table:
                            response += f"❌ **{table['name']}:** {table['error']}\n"
                        else:
                            response += f"📋 **{table['name']}** ({table['column_count']} columns)\n"
                    
                    response += f"\n💡 **Tip:** Use `get_table_info(\"TableName\")` for detailed analysis with sample data"
            else:
                response = f"❌ **Error:** {result['error']}"
        
        elif name == "get_power_query_info":
            result = await analyzer.get_power_query_info()
            
            if result["success"]:
                power_query = result.get("power_query", [])
                m_parameters = result.get("m_parameters", [])
                
                response = f"""🔧 **Power Query Analysis**

📊 **Power Query M Code ({len(power_query)} queries):**
"""
                if power_query:
                    for i, query in enumerate(power_query[:5], 1):
                        table_name = query.get('TableName', f'Query_{i}')
                        expression = query.get('Expression', '')
                        response += f"\n**{i}. {table_name}:**\n"
                        response += f"```\n{expression[:200]}{'...' if len(expression) > 200 else ''}\n```\n"
                    
                    if len(power_query) > 5:
                        response += f"\n... and {len(power_query) - 5} more queries"
                else:
                    response += " None found\n"
                
                response += f"""
📋 **M Parameters ({len(m_parameters)}):**
"""
                if m_parameters:
                    for i, param in enumerate(m_parameters[:5], 1):
                        param_name = param.get('ParameterName', f'Parameter_{i}')
                        description = param.get('Description', 'No description')
                        response += f"   {i}. **{param_name}**: {description}\n"
                    
                    if len(m_parameters) > 5:
                        response += f"   ... and {len(m_parameters) - 5} more parameters\n"
                else:
                    response += " None found\n"
            else:
                response = f"❌ **Error:** {result['error']}"
        
        elif name == "get_model_metadata":
            result = await analyzer.get_model_metadata()
            
            if result["success"]:
                metadata = result.get("metadata", {})
                model_size = result.get("size", 0)
                statistics = result.get("statistics", [])
                
                response = f"""📊 **Model Metadata & Statistics**

📏 **Model Size:** {model_size:,} bytes ({model_size/(1024*1024):.2f} MB)

🔍 **Metadata:**
"""
                if metadata:
                    if isinstance(metadata, list):
                        for i, item in enumerate(metadata[:10], 1):
                            if isinstance(item, dict):
                                for key, value in item.items():
                                    response += f"   • **{key}**: {value}\n"
                            else:
                                response += f"   {i}. {item}\n"
                    else:
                        for key, value in metadata.items():
                            response += f"   • **{key}**: {value}\n"
                else:
                    response += " No metadata available\n"
                
                response += f"""
📈 **Statistics ({len(statistics)} entries):**
"""
                if statistics:
                    # Group by table for better readability
                    table_stats = {}
                    for stat in statistics:
                        table_name = stat.get('TableName', 'Unknown')
                        if table_name not in table_stats:
                            table_stats[table_name] = []
                        table_stats[table_name].append(stat)
                    
                    for table_name, stats in list(table_stats.items())[:5]:  # Show first 5 tables
                        response += f"\n**{table_name}:**\n"
                        for stat in stats[:3]:  # First 3 columns per table
                            column = stat.get('ColumnName', 'Unknown')
                            cardinality = stat.get('Cardinality', 'N/A')
                            response += f"   • {column}: {cardinality:,} unique values\n" if str(cardinality).isdigit() else f"   • {column}: {cardinality}\n"
                    
                    if len(table_stats) > 5:
                        response += f"\n... and {len(table_stats) - 5} more tables with statistics"
                else:
                    response += " No statistics available\n"
            else:
                response = f"❌ **Error:** {result['error']}"
                
        elif name == "get_config":
            response = f"""⚙️ **PowerBI MCP Server Configuration**

📁 **Allowed Paths:**
"""
            for path in config.config["allowed_paths"]:
                response += f"   • {path}\n"
            
            response += f"""
📏 **Limits:**
• **Max File Size:** {config.config['max_file_size_mb']} MB
• **Max Sample Rows:** {config.config['max_sample_rows']:,}
• **Temp Cleanup:** {'Enabled' if config.config['temp_cleanup'] else 'Disabled'}

🔧 **Dependencies:**
• **PBIXRay:** {'✅ Available' if PBIXRAY_AVAILABLE else '❌ Not installed'}

📝 **Config File:** {config.config_file}"""
            
        else:
            response = f"❌ **Unknown tool:** {name}"
            
        return [TextContent(type="text", text=response)]
        
    except Exception as e:
        logger.error(f"Tool execution error: {e}")
        logger.error(traceback.format_exc())
        error_response = f"❌ **Tool Error in {name}:** {str(e)}\n\nCheck server logs for details."
        return [TextContent(type="text", text=error_response)]

# Cleanup on exit
import atexit
atexit.register(lambda: asyncio.create_task(analyzer.cleanup_resources()) if hasattr(analyzer, 'cleanup_resources') else None)

async def main():
    """Main server entry point"""
    logger.info("Starting PowerBI MCP Server...")
    logger.info(f"PBIXRay available: {PBIXRAY_AVAILABLE}")
    logger.info(f"Allowed paths: {config.config['allowed_paths']}")
    
    # Use stdio_server for Claude Desktop integration
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )

if __name__ == "__main__":
    asyncio.run(main())